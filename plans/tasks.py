from celery import shared_task
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from datetime import timedelta, datetime
import logging
from django.conf import settings 


from .models import Plan, Stop, Leg
from .providers.google_places import GooglePlacesProvider
from .providers.google_directions import GoogleDirectionsProvider
from .providers.weather import WeatherProvider
from .llm_service import LLMPlannerService
from .utils.mode_recommendation import ModeRecommendationEngine
from .utils.swap_scoring import SwapScoringEngine
from .route_optimizer import SpatialRouteOptimizer, haversine_distance
from .utils.occasion_profiles import get_occasion_profile
from .utils.occasion_scoring import apply_occasion_intelligence



# READY NUEVOS IMPORTS PARA THEME ENGINE V2
from plans.services.scoring_router import score_swap_candidates, validate_theme, get_available_themes  # READY NUEVO
from plans.services.engines.time_engine import calculate_slot_time, is_open_at  # READY NUEVO
from plans.services.engines.scoring_engine import normalize_place  # READY NUEVO
from plans.constants.dayparts import get_daypart  
from plans.utils.scoring_breakdown import ScoringBreakdown
from plans.utils.why_selector import WhyDistributor


logger = logging.getLogger(__name__)


@shared_task
def generate_plan_task(plan_id):
    """
    Generate a complete plan with spatial optimization
    """
    try:
        plan = Plan.objects.get(id=plan_id)
        inputs = plan.inputs_json
        
        logger.info(f"Starting plan generation for {plan_id}")
        
        # ========== THEME ENGINE V2: Extract and save theme/budget ==========
        if settings.USE_THEME_ENGINE_V2:
            theme = inputs.get('theme')
            budget_feeling = inputs.get('budget_feeling') or inputs.get('budget', 'normal')
            mode = inputs.get('mode', 'today')
            
            # Validate theme
            if theme and not validate_theme(mode, theme):
                logger.warning(f"Invalid theme '{theme}' for mode '{mode}', ignoring")
                theme = None
            
            # Save to plan
            plan.theme = theme
            plan.budget_feeling = budget_feeling
            plan.save()
            
            logger.info(f"  Theme Engine V2: mode={mode}, theme={theme}, budget={budget_feeling}")

        start_time = parse_datetime(inputs.get('start_time'))
        end_time = parse_datetime(inputs.get('end_time'))
        
        if not start_time or not end_time:
            logger.error("Invalid start_time or end_time")
            plan.status = 'failed'
            plan.save()
            return
        
        plan.start_time_utc = start_time
        plan.end_time_utc = end_time
        plan.save()
        
        # 1. Weather snapshot
        weather_provider = WeatherProvider()
        weather = weather_provider.get_weather_by_city(
            inputs.get('city_name', 'Berlin')
        )
        plan.weather_snapshot_json = weather
        plan.save()
        
        logger.info(f" Weather: {weather.get('condition', 'unknown')}, {weather.get('temperature')}°C")
        
        # 2. Fetch candidate places
        places_provider = GooglePlacesProvider()
        categories = _determine_categories(inputs['mode'], inputs.get('mood', 'curious'))
        
        all_candidates = []
        for category in categories:
            candidates = places_provider.search_places(
                city_name=inputs.get('city_name'),
                category=category,
                radius_km=inputs.get('radius_km', 5.0),
                budget=inputs.get('budget'),
                open_now=False
            )
            all_candidates.extend(candidates)

                # ========== V2: Enrich top candidates with full details ==========
        if settings.USE_THEME_ENGINE_V2:
            logger.info("Enriching top candidates with Place Details...")
            
            # Sort by rating to enrich the best ones first
            all_candidates.sort(key=lambda x: x.get('rating', 0), reverse=True)
            
            # Enrich top 20 candidates (across all categories)
            all_candidates = places_provider.enrich_candidates_with_details(
                all_candidates, 
                max_to_enrich=20
            )
        
        logger.info(f" LOC -  Found {len(all_candidates)} candidate places")
        
        if not all_candidates:
            plan.status = 'failed'
            plan.save()
            logger.error("No candidates found")
            return
        
        # 3. SPATIAL OPTIMIZATION
        logger.info("  Starting spatial optimization...")
        
        optimizer = SpatialRouteOptimizer(inputs)
        
        clusters = optimizer.cluster_candidates(all_candidates)
        logger.info(f"  Created {len(clusters)} spatial clusters")
        
        start_location = inputs.get('current_location')
        
        if not start_location and all_candidates:
            start_location = {
                'lat': float(all_candidates[0]['lat']),
                'lng': float(all_candidates[0]['lng'])
            }
            logger.info(f"Using first candidate as start location")
        
        selected_clusters = optimizer.select_clusters(clusters, start_location)
        logger.info(f"READY Selected {len(selected_clusters)} clusters for route")
        
        for cluster in selected_clusters:
            for candidate in cluster['candidates']:
                candidate['cluster_id'] = cluster['id']
                candidate['cluster_name'] = cluster.get('name', f"Area {cluster['id']}")
        
        filtered_candidates = []
        for cluster in selected_clusters:
            filtered_candidates.extend(cluster['candidates'])
        
        logger.info(f"TARGET Filtered to {len(filtered_candidates)} candidates in selected clusters")
        
        # Weather adaptation
        from .utils.weather_adapter import WeatherAdapter
        weather_adapter = WeatherAdapter()
        
        weather_condition = weather_adapter.should_adapt_for_weather(weather)
        
        if weather_condition:
            logger.info(f"  Adapting plan for {weather_condition} weather")
            filtered_candidates = weather_adapter.filter_candidates_by_weather(
                filtered_candidates, 
                weather_condition
            )
        
        # Occasion Intelligence
        logger.info("  Applying Occasion Intelligence...")
        occasion_profile = get_occasion_profile(
            mode=inputs.get('mode', 'today'),
            inputs=inputs
        )
        logger.info(f"  Using profile: {occasion_profile.name}")
        
        filtered_candidates = apply_occasion_intelligence(
            candidates=filtered_candidates,
            occasion_profile=occasion_profile,
            position='any'
        )
        
        logger.info(f"TARGET Candidates re-ranked by occasion fit")
        
        # 4. LLM
        llm_service = LLMPlannerService()
        
        enhanced_inputs = inputs.copy()
        enhanced_inputs['clusters'] = selected_clusters
        enhanced_inputs['start_location'] = start_location
        
        try:
            itinerary = llm_service.generate_itinerary(
                inputs=enhanced_inputs,
                candidates=filtered_candidates,
                weather=weather
            )
        except Exception as e:
            logger.error(f"❌ LLM generation failed: {e}", exc_info=True)
            plan.status = 'failed'
            plan.save()
            return
        
        proposed_stops = itinerary.get('stops', [])
        logger.info(f" LLM proposed {len(proposed_stops)} stops")
        
        # 5. Validate proposed stops
        candidate_map = {c['place_id']: c for c in filtered_candidates}
        valid_stops = []
        
        for stop_data in proposed_stops:
            place_id = stop_data.get('place_id')
            if place_id not in candidate_map:
                logger.warning(f"LLM proposed unknown place_id: {place_id}")
                continue
            
            place = candidate_map[place_id]
            valid_stops.append({
                'stop_data': stop_data,
                'place': place,
                'location': {'lat': float(place['lat']), 'lng': float(place['lng'])},
                'cluster_id': place.get('cluster_id'),
                'cluster_name': place.get('cluster_name')
            })
        
        if not valid_stops:
            plan.status = 'failed'
            plan.save()
            logger.error("No valid stops after validation")
            return
        
        logger.info(f"READY Validated {len(valid_stops)} stops")
        
        # 6. Optimize route order
        logger.info("SWAP -Optimizing stop order...")
        optimized_stops = optimizer.optimize_stop_order(valid_stops, selected_clusters)
        
        # 7. Calculate route quality score
        route_score = optimizer.calculate_route_score(optimized_stops)
        logger.info(f"  Route quality score: {route_score:.1f}/100")
        
        if route_score < 70:
            logger.warning("WARNING -  Route quality too low, but proceeding anyway...")
        
        plan.route_quality_score = route_score
        plan.clusters_visited = len(selected_clusters)
        plan.optimization_metadata = {
            'clusters_considered': len(clusters),
            'clusters_selected': len(selected_clusters),
            'route_score': route_score
        }
        plan.save()
        
        # Clear existing stops and legs
        logger.info(" Clearing existing stops and legs...")
        plan.stops.all().delete()
        plan.legs.all().delete()
        
        # ========== 8. Persist stops WITH WHY_NOW ==========
        current_time = plan.start_time_utc
        total_walking = 0
        
        # NUEVO: Preparar lista para WhyDistributor
        stops_with_breakdowns = []
        
        for i, item in enumerate(optimized_stops):
            stop_data = item['stop_data']
            place = item['place']
            duration_min = stop_data.get('duration_min', 60)
            
            # ========== THEME ENGINE V2: Calculate daypart and check opening hours ==========
            if settings.USE_THEME_ENGINE_V2:
                # Convert to local time (assume UTC for now, improve with timezone later)
                import pytz
                timezone_str = inputs.get('timezone', 'UTC')
                try:
                    tz = pytz.timezone(timezone_str)
                    dt_local = current_time.astimezone(tz)
                except:
                    dt_local = current_time
                
                # Calculate daypart
                daypart = get_daypart(dt_local)
                
                # Check opening hours
                is_open, confidence, reason = is_open_at(
                    place,
                    dt_local,
                    duration_min
                )
                
                logger.info(f"   Stop {i}: {place['name']} @ {daypart} - Open: {is_open} ({confidence})")
            else:
                daypart = None
                is_open = None
                confidence = None
                reason = None
            
            # CREAR STOP (sin save todavía)
            stop = Stop(
                plan=plan,
                order_index=i,
                place_provider='google',
                place_id=place['place_id'],
                name=place['name'],
                lat=place['lat'],
                lng=place['lng'],
                photo_reference=place.get('photo_reference'),
                category=place.get('category', 'other'),
                tags=stop_data.get('tags', []),
                cluster_id=item.get('cluster_id'),
                cluster_name=item.get('cluster_name', ''),
                start_time_utc=current_time,
                duration_min=duration_min,
                priority=stop_data.get('priority', 'nice'),
                reason_short=stop_data.get('reason', ''),
                is_indoor=place.get('is_indoor'),
                price_level=place.get('price_level'),
                rating=place.get('rating'),
                ai_reasoning=stop_data.get('reason', ''),
                open_status_json=place.get('opening_hours', {}),
                # ========== NEW FIELDS (THEME ENGINE V2) ==========
                planned_daypart=daypart,
                business_status=place.get('business_status'),
                opening_hours_json=place.get('opening_hours'),
                open_status_at_planned_time=is_open,
                open_confidence=confidence,
                open_status_reason=reason,
                place_types=place.get('types'),
                popularity=place.get('user_ratings_total')
            )
            
            # NUEVO: Crear scoring breakdown
            breakdown = ScoringBreakdown()
            
            # CRÍTICO: Añadir TODOS los scores que tengas disponible
            # Estos son los factores que usa tu LLM/scoring
            # Ajusta según lo que realmente tengas en 'place' o 'stop_data'
            
            # Distancia (si tienes)
            if 'distance_score' in place:
                breakdown.add('distance_score', place['distance_score'])
            elif item.get('location'):
                # Calcular distancia aproximada si no está
                if i > 0:
                    prev_item = optimized_stops[i-1]
                    dist = haversine_distance(
                        (float(prev_item['location']['lat']), float(prev_item['location']['lng'])),
                        (float(item['location']['lat']), float(item['location']['lng']))
                    )
                    # Normalizar: <500m = 1.5, >2km = 0.3
                    dist_score = max(0.3, 1.5 - (dist / 2000))
                    breakdown.add('distance_score', dist_score)
            
            # Rating score
            if place.get('rating'):
                # Normalizar rating: 4.5+ = 1.0, <3.0 = 0.3
                rating_score = max(0.3, (place['rating'] - 3.0) / 2.0)
                breakdown.add('rating_score', rating_score)
            
            # Opening hours score (si está abierto)
            if is_open:
                breakdown.add('timing_score', 1.2)
            elif is_open is False:
                breakdown.add('timing_score', -0.5)
            
            # Position score (primer y último stop son importantes)
            if i == 0:
                breakdown.add('position_score', 1.3)
            elif i == len(optimized_stops) - 1:
                breakdown.add('position_score', 1.1)
            
            # Cluster coherence (si está en el cluster correcto)
            if item.get('cluster_id'):
                breakdown.add('flow_score', 0.8)
            
            # Price level match
            target_budget = inputs.get('budget', 'normal')
            price_level = place.get('price_level')
            if price_level is not None:
                budget_map = {'cheap': 1, 'normal': 2, 'fancy': 3}
                target_price = budget_map.get(target_budget, 2)
                price_diff = abs(price_level - target_price)
                budget_score = max(0.3, 1.0 - (price_diff * 0.3))
                breakdown.add('budget_score', budget_score)
            
            # Mood/vibe score (aproximado basado en category)
            mood = inputs.get('mood', 'curious')
            category = place.get('category', '')
            
            mood_category_match = {
                'cozy': ['cafe', 'bookstore', 'park'],
                'fun': ['activity', 'entertainment', 'bar'],
                'curious': ['museum', 'landmark', 'bookstore'],
                'memorable': ['landmark', 'viewpoint', 'restaurant'],
                'surprise': ['activity', 'entertainment']
            }
            
            if category in mood_category_match.get(mood, []):
                breakdown.add('mood_score', 1.0)
            
            # Weather score (si es indoor y hace mal tiempo)
            if weather and place.get('is_indoor'):
                condition = weather.get('condition', '').lower()
                if 'rain' in condition or 'storm' in condition:
                    breakdown.add('weather_score', 1.2)
            
            # NUEVO: Guardar para procesamiento posterior
            stops_with_breakdowns.append({
                'stop': stop,
                'breakdown': breakdown,
            })
            
            current_time += timedelta(minutes=duration_min)
        
        logger.info(f" Created {len(stops_with_breakdowns)} stops (not saved yet)")
        
        # ========== NUEVO: Distribuir "why_now" reasons ==========
        logger.info("  Assigning 'why_now' reasons...")
        stops = WhyDistributor.distribute_why_reasons(stops_with_breakdowns)
        
        # ========== NUEVO: Ahora sí guardar stops con why_now ==========
        for stop in stops:
            stop.save()
        
        stops_with_why = [s for s in stops if s.why_now]
        logger.info(f"  Assigned {len(stops_with_why)} 'why_now' reasons")
        logger.info(" Stops persisted to database")
        
        # 9. Compute legs
        directions_provider = GoogleDirectionsProvider()
        mode_engine = ModeRecommendationEngine()
        
        stops = plan.stops.all().order_by('order_index')
        
        for i in range(len(stops) - 1):
            from_stop = stops[i]
            to_stop = stops[i + 1]
            
            origin = (float(from_stop.lat), float(from_stop.lng))
            destination = (float(to_stop.lat), float(to_stop.lng))
            
            modes_data = {}
            for mode in ['walk', 'bike', 'drive']:
                try:
                    result = directions_provider.get_directions(
                        origin=origin,
                        destination=destination,
                        mode=mode
                    )
                    modes_data[mode] = result
                    
                    if mode == 'walk':
                        total_walking += result.get('distance_m', 0)
                        
                except Exception as e:
                    logger.error(f"Directions failed for {mode}: {e}")
            
            recommendation = mode_engine.recommend_mode(
                modes_data=modes_data,
                energy=inputs.get('energy', 2),
                weather=weather,
                fatigue_score=0,
                avoid_constraints=inputs.get('avoid', [])
            )
            
            leg = Leg.objects.create(
                plan=plan,
                from_stop=from_stop,
                to_stop=to_stop,
                modes_json=modes_data,
                recommended_mode=recommendation['mode'],
                recommended_duration_sec=modes_data.get(recommendation['mode'], {}).get('duration_sec', 0),
                recommended_distance_m=modes_data.get(recommendation['mode'], {}).get('distance_m', 0),
                recommended_reason=recommendation['reason'],
                ai_pick_reason=recommendation['reason']
            )
            
            if weather_condition:
                adaptation = weather_adapter.adapt_transport_for_weather(leg, weather_condition)
                
                if adaptation:
                    leg.recommended_mode = adaptation['recommended_mode']
                    leg.recommended_duration_sec = adaptation['recommended_duration_sec']
                    leg.recommended_distance_m = adaptation['recommended_distance_m']
                    leg.recommended_reason = adaptation['recommended_reason']
                    leg.save()
                    
                    logger.info(f"  Weather-adapted: {from_stop.name} → {to_stop.name}")
        
        logger.info(f"  Created {len(stops) - 1} legs")
        
        plan.total_walking_distance_m = total_walking
        plan.status = 'ready'
        plan.save()
        
        logger.info(f"READY Plan {plan_id} ready! Score: {route_score:.1f}, Walking: {total_walking}m")
        
    except Exception as e:
        logger.error(f"❌ Plan generation failed: {e}", exc_info=True)
        try:
            plan = Plan.objects.get(id=plan_id)
            plan.status = 'failed'
            plan.save()
        except:
            pass

    

@shared_task(bind=True)
def swap_stop_task(self, plan_id: str, stop_id: str, reason: str):
    """
    Swap a stop with a replacement - FAST & SMART
    """
    try:
        plan = Plan.objects.get(id=plan_id)
        old_stop = Stop.objects.get(id=stop_id, plan=plan)
        
        logger.info(f"SWAP -FAST Swap: {old_stop.name} in plan {plan_id}")
        logger.info(f"   Reason: {reason}")
        
        # Check if locked
        if plan.confidence_locked:
            logger.info("🔒 Plan is confidence locked - swap rejected")
            plan.status = 'failed'
            plan.save()
            return
        
        # Increment swap counter
        plan.swap_count += 1
        plan.save()
        logger.info(f"  Swap count: {plan.swap_count}")
        
        inputs = plan.inputs_json or {}
        
        # READY OPTIMIZACIÓN 1: Buscar cerca del stop actual
        lat = float(old_stop.lat)
        lng = float(old_stop.lng)
        
        logger.info(f" LOC -  Searching near current location ({lat:.4f}, {lng:.4f})")
        logger.info(f"TARGET Looking for: {old_stop.category} (SAME CATEGORY ONLY)")
        
        # READY CRÍTICO: Obtener TODOS los place_ids del plan actual para excluirlos
        existing_place_ids = list(plan.stops.all().values_list('place_id', flat=True))
        logger.info(f"🚫 Excluding {len(existing_place_ids)} existing places from plan")
        
        # READY OPTIMIZACIÓN 2: Radio más pequeño, SOLO misma categoría
        places_provider = GooglePlacesProvider()
        
        all_candidates = places_provider.search_places(
            location=(lat, lng),
            category=old_stop.category,  # READY SOLO misma categoría
            radius_km=5,  # READY Radio ampliado para más opciones
            exclude_place_ids=existing_place_ids  # READY Excluir TODOS los del plan
        )
        
        logger.info(f" LOC -  Found {len(all_candidates)} candidates for {old_stop.category}")
        
        # READY CRÍTICO: Filtrar SOLO misma categoría (doble verificación)
        candidates = [
            c for c in all_candidates 
            if c.get('category') == old_stop.category 
            and c['place_id'] not in existing_place_ids
        ]
        
        logger.info(f"READY Filtered to {len(candidates)} candidates (same category, not in plan)")
        
        if not candidates:
            logger.error(f"❌ No new {old_stop.category} candidates found nearby")
            plan.status = 'failed'
            plan.save()
            return
        

        # READY OPTIMIZACIÓN 3: Filtrar y limitar
        candidates = [c for c in all_candidates if c['place_id'] != old_stop.place_id]
        candidates = candidates[:15]
        # Preferir misma categoría
        same_category = [c for c in candidates if c.get('category') == old_stop.category]
        if same_category:
            candidates = same_category[:15]  # Top 15 de misma categoría
            logger.info(f"READY Using {len(candidates)} same-category candidates")
        else:
            candidates = candidates[:15]
            logger.info(f"WARNING -  No same-category, using {len(candidates)} mixed candidates")
        
        # Apply filters based on reason
        if reason == 'too_expensive':
            # Handle None price_level safely
            current_price = old_stop.price_level if old_stop.price_level is not None else 2
            candidates = [
                c for c in candidates 
                if (c.get('price_level') is not None and c.get('price_level') <= current_price)
                or c.get('price_level') is None  # Include places with unknown price
            ]
            logger.info(f"💰 Filtered to {len(candidates)} cheaper or unknown-price options")

        if not candidates:
            logger.error("❌ No candidates after filtering")
            plan.status = 'failed'
            plan.save()
            return
        
        # READY OPTIMIZACIÓN 4: Scoring inteligente
        logger.info("TARGET Scoring candidates...")
        
        from .utils.swap_scoring import SwapScoringEngine
        
        stop_index = old_stop.order_index
        all_stops = list(plan.stops.all().order_by('order_index'))
        
        prev_stop = all_stops[stop_index - 1] if stop_index > 0 else None
        next_stop = all_stops[stop_index + 1] if stop_index < len(all_stops) - 1 else None
        
        constraints = {
            'category': old_stop.category,
        }
        
        
        # ========== THEME ENGINE V2: Use scoring router ==========
        if settings.USE_THEME_ENGINE_V2:
            logger.info("  Using Theme Engine V2 for swap scoring")
            
            # Build context for V2
            import pytz
            timezone_str = inputs.get('timezone', 'UTC')
            try:
                tz = pytz.timezone(timezone_str)
                dt_local = old_stop.start_time_utc.astimezone(tz)
            except:
                dt_local = old_stop.start_time_utc
            
            daypart = get_daypart(dt_local)
            
            swap_context = {
                'plan_id': str(plan.id),
                'mode': inputs.get('mode', 'today'),
                'theme': plan.theme,
                'dt_local': dt_local,
                'duration_min': old_stop.duration_min,
                'daypart': daypart,
                'budget_feeling': plan.budget_feeling or 'normal',
                'avoid_list': inputs.get('avoid', []),
                'prev_stop': {'lat': float(prev_stop.lat), 'lng': float(prev_stop.lng)} if prev_stop else None,
                'next_stop': {'lat': float(next_stop.lat), 'lng': float(next_stop.lng)} if next_stop else None,
            }
            
            best_candidate = score_swap_candidates(
                candidates=candidates,
                current_stop=old_stop,
                prev_stop=prev_stop,
                next_stop=next_stop,
                constraints=constraints,
                context=swap_context
            )

            # ========== HARD FILTER: Prefer open places ==========
            if best_candidate:
                # Check if best candidate is closed
                best_is_closed = best_candidate.get('open_status_at_planned_time') is False
                
                if best_is_closed:
                    logger.warning(f"[FILTER] Best candidate '{best_candidate.get('name')}' is CLOSED")
                    
                    # Try to find open alternatives
                    open_candidates = [
                        c for c in candidates 
                        if c.get('open_status_at_planned_time') is not False  # True or None (unknown)
                    ]
                    
                    if open_candidates:
                        logger.info(f"[FILTER] Found {len(open_candidates)} open alternatives, re-scoring...")
                        
                        # Re-score only open candidates
                        best_open = score_swap_candidates(
                            candidates=open_candidates,
                            current_stop=old_stop,
                            prev_stop=prev_stop,
                            next_stop=next_stop,
                            constraints=constraints,
                            context=swap_context
                        )
                        
                        if best_open:
                            logger.info(f"[FILTER] Swapped to open alternative: {best_open.get('name')}")
                            best_candidate = best_open
                        else:
                            logger.warning("[FILTER] Re-scoring failed, keeping closed candidate")
                    else:
                        logger.warning("[FILTER] No open alternatives available, keeping closed candidate")
                else:
                    # Best candidate is open or unknown - all good
                    open_status = best_candidate.get('open_status_at_planned_time')
                    if open_status is True:
                        logger.info(f"[FILTER] Selected candidate is OPEN ✓")
                    else:
                        logger.info(f"[FILTER] Selected candidate has unknown hours")

        else:
            logger.info("WARNING -  Using legacy swap scoring")
            scoring_engine = SwapScoringEngine()
            
            best_candidate = scoring_engine.score_candidates(
                candidates=candidates,
                current_stop=old_stop,
                prev_stop=prev_stop,
                next_stop=next_stop,
                constraints=constraints
            )
        
        if not best_candidate:
            logger.error("❌ No suitable replacement found by scoring")
            plan.status = 'failed'
            plan.save()
            return
        
        # READY VERIFICAR que NO sea el mismo lugar
        if best_candidate['place_id'] == old_stop.place_id:
            logger.warning(f"WARNING -  Best candidate is same place!")
            
            candidates_filtered = [c for c in candidates if c['place_id'] != old_stop.place_id]
            
            if candidates_filtered:
                # Re-score with filtered candidates using same engine
                if settings.USE_THEME_ENGINE_V2:
                    best_candidate = score_swap_candidates(
                        candidates=candidates_filtered,
                        current_stop=old_stop,
                        prev_stop=prev_stop,
                        next_stop=next_stop,
                        constraints=constraints,
                        context=swap_context
                    )
                else:
                    scoring_engine = SwapScoringEngine()
                    best_candidate = scoring_engine.score_candidates(
                        candidates=candidates_filtered,
                        current_stop=old_stop,
                        prev_stop=prev_stop,
                        next_stop=next_stop,
                        constraints=constraints
                    )
                
                if not best_candidate:
                    logger.error("❌ No alternative candidates")
                    plan.status = 'failed'
                    plan.save()
                    return
                    
                logger.info(f"READY Using alternative: {best_candidate['name']}")
            else:
                logger.error("❌ No alternative candidates available")
                plan.status = 'failed'
                plan.save()
                return
        
        logger.info(f"READY Selected: {best_candidate['name']}")
        logger.info(f"   Category: {best_candidate.get('category')}")
        logger.info(f"   Rating: {best_candidate.get('rating')}")
        logger.info(f"   Price: {best_candidate.get('price_level')}")
        
        new_candidate = best_candidate
        
        # READY Save previous state for undo
        previous_data = {
            'place_id': old_stop.place_id,
            'name': old_stop.name,
            'lat': str(old_stop.lat),
            'lng': str(old_stop.lng),
            'category': old_stop.category,
            'tags': old_stop.tags,
            'rating': old_stop.rating,
            'price_level': old_stop.price_level,
            'is_indoor': old_stop.is_indoor,
            'reason_short': old_stop.reason_short,
            'ai_reasoning': old_stop.ai_reasoning,
        }
        
    
# ========== Update the stop WITH SCORING BREAKDOWN ==========
        old_stop.previous_stop_data = previous_data
        old_stop.swapped_at = timezone.now()
        old_stop.swap_reason = reason
        
        old_stop.place_id = new_candidate['place_id']
        old_stop.photo_reference = new_candidate.get('photo_reference')
        old_stop.name = new_candidate['name']
        old_stop.lat = new_candidate['lat']
        old_stop.lng = new_candidate['lng']
        old_stop.category = new_candidate.get('category', old_stop.category)
        old_stop.tags = new_candidate.get('tags', [])
        old_stop.rating = new_candidate.get('rating', 0)
        old_stop.price_level = new_candidate.get('price_level')
        old_stop.is_indoor = new_candidate.get('is_indoor', True)
        old_stop.reason_short = 'Better option found'
        old_stop.ai_reasoning = f"Replaced due to: {reason}"
        
        # ========== THEME ENGINE V2: Update new fields ==========
        if settings.USE_THEME_ENGINE_V2 and isinstance(new_candidate, dict):
            old_stop.business_status = new_candidate.get('business_status')
            old_stop.opening_hours_json = new_candidate.get('opening_hours')
            old_stop.place_types = new_candidate.get('types')
            old_stop.popularity = new_candidate.get('user_ratings_total')
            
            # Recalculate open status for new place
            import pytz
            timezone_str = inputs.get('timezone', 'UTC')
            try:
                tz = pytz.timezone(timezone_str)
                dt_local = old_stop.start_time_utc.astimezone(tz)
            except:
                dt_local = old_stop.start_time_utc
            
            is_open, confidence, open_reason = is_open_at(
                new_candidate,
                dt_local,
                old_stop.duration_min
            )
            
            old_stop.open_status_at_planned_time = is_open
            old_stop.open_confidence = confidence
            old_stop.open_status_reason = open_reason
            
            logger.info(f"   New place open status: {is_open} ({confidence})")
        
        # ========== NUEVO: Crear scoring breakdown para el swap ==========
        breakdown = ScoringBreakdown()
        
        # Distancia a stops vecinos
        if prev_stop:
            dist_prev = haversine_distance(
                (float(prev_stop.lat), float(prev_stop.lng)),
                (float(old_stop.lat), float(old_stop.lng))
            )
            dist_score_prev = max(0.3, 1.5 - (dist_prev / 2000))
            breakdown.add('distance_score', dist_score_prev)
        
        if next_stop:
            dist_next = haversine_distance(
                (float(old_stop.lat), float(old_stop.lng)),
                (float(next_stop.lat), float(next_stop.lng))
            )
            dist_score_next = max(0.3, 1.5 - (dist_next / 2000))
            # Promediar con prev
            if prev_stop:
                avg_dist = (breakdown.get_factor_score('distance_score') + dist_score_next) / 2
                breakdown.add('distance_score', avg_dist)
            else:
                breakdown.add('distance_score', dist_score_next)
        
        # Rating
        if new_candidate.get('rating'):
            rating_score = max(0.3, (new_candidate['rating'] - 3.0) / 2.0)
            breakdown.add('rating_score', rating_score)
        
        # Score del swap (por qué se eligió este)
        if 'score' in new_candidate:
            breakdown.add('swap_quality_score', new_candidate['score'])
        
        # Guardar breakdown
        old_stop.score_breakdown = breakdown.to_dict()
        
        # NUEVO: Recalcular why_now para este stop
        stop_context = {
            'is_first': old_stop.order_index == 0,
            'is_last': old_stop.order_index == len(all_stops) - 1,
            'order': old_stop.order_index,
            'stop_type': old_stop.category,
            'previous_stop_has_why': prev_stop.why_now if prev_stop else False,
            'total_why_in_plan': len([s for s in all_stops if s.why_now]),
        }
        
        from plans.utils.why_selector import WhySelector
        why_now = WhySelector.select_why(breakdown, stop_context)
        
        if why_now:
            old_stop.why_now = why_now
            logger.info(f"   Assigned why_now: '{why_now}'")
        else:
            old_stop.why_now = None
        
        old_stop.save()

        
        logger.info(f" Stop updated in database")
        
        # READY Recalcular legs
        logger.info("SWAP -Recalculating routes...")
        
        from .providers.google_directions import GoogleDirectionsProvider
        from .utils.mode_recommendation import ModeRecommendationEngine
        
        directions_provider = GoogleDirectionsProvider()
        mode_engine = ModeRecommendationEngine()
        
        # Recalculate leg FROM previous stop TO new stop
        if prev_stop:
            logger.info(f"   Leg 1: {prev_stop.name} → {old_stop.name}")
            
            origin = (float(prev_stop.lat), float(prev_stop.lng))
            destination = (float(old_stop.lat), float(old_stop.lng))
            
            Leg.objects.filter(plan=plan, from_stop=prev_stop, to_stop=old_stop).delete()
            
            modes_data = {}
            for mode in ['walk', 'bike', 'drive']:
                try:
                    result = directions_provider.get_directions(origin=origin, destination=destination, mode=mode)
                    modes_data[mode] = result
                except Exception as e:
                    logger.error(f"Directions failed for {mode}: {e}")
            
            recommendation = mode_engine.recommend_mode(
                modes_data=modes_data,
                energy=inputs.get('energy', 2),
                weather=plan.weather_snapshot_json or {},
                fatigue_score=0,
                avoid_constraints=inputs.get('avoid', [])
            )
            
            Leg.objects.create(
                plan=plan,
                from_stop=prev_stop,
                to_stop=old_stop,
                modes_json=modes_data,
                recommended_mode=recommendation['mode'],
                recommended_duration_sec=modes_data.get(recommendation['mode'], {}).get('duration_sec', 0),
                recommended_distance_m=modes_data.get(recommendation['mode'], {}).get('distance_m', 0),
                recommended_reason=recommendation['reason'],
                ai_pick_reason=recommendation['reason']
            )
            
            logger.info(f"   READY Leg 1 recalculated")
        
        # Recalculate leg FROM new stop TO next stop
        if next_stop:
            logger.info(f"   Leg 2: {old_stop.name} → {next_stop.name}")
            
            origin = (float(old_stop.lat), float(old_stop.lng))
            destination = (float(next_stop.lat), float(next_stop.lng))
            
            Leg.objects.filter(plan=plan, from_stop=old_stop, to_stop=next_stop).delete()
            
            modes_data = {}
            for mode in ['walk', 'bike', 'drive']:
                try:
                    result = directions_provider.get_directions(origin=origin, destination=destination, mode=mode)
                    modes_data[mode] = result
                except Exception as e:
                    logger.error(f"Directions failed for {mode}: {e}")
            
            recommendation = mode_engine.recommend_mode(
                modes_data=modes_data,
                energy=inputs.get('energy', 2),
                weather=plan.weather_snapshot_json or {},
                fatigue_score=0,
                avoid_constraints=inputs.get('avoid', [])
            )
            
            Leg.objects.create(
                plan=plan,
                from_stop=old_stop,
                to_stop=next_stop,
                modes_json=modes_data,
                recommended_mode=recommendation['mode'],
                recommended_duration_sec=modes_data.get(recommendation['mode'], {}).get('duration_sec', 0),
                recommended_distance_m=modes_data.get(recommendation['mode'], {}).get('distance_m', 0),
                recommended_reason=recommendation['reason'],
                ai_pick_reason=recommendation['reason']
            )
            
            logger.info(f"   READY Leg 2 recalculated")
        
        # Mark plan as ready
        plan.status = 'ready'
        plan.save()
        
        logger.info(f"READY FAST Swap complete! ({old_stop.name} → {new_candidate['name']})")
        
    except Exception as e:
        logger.error(f"❌ Swap task failed: {e}", exc_info=True)
        try:
            plan = Plan.objects.get(id=plan_id)
            plan.status = 'failed'
            plan.save()
        except:
            pass


@shared_task(bind=True)
def delay_replan_task(self, plan_id: str, stop_id: str, delta_min: int):
    """
    Delay and replan remaining stops
    """
    try:
        plan = Plan.objects.get(id=plan_id)
        delayed_stop = Stop.objects.get(id=stop_id, plan=plan)
        
        logger.info(f"🕐 Delaying stop {delayed_stop.name} by {delta_min} minutes")
        
        all_stops = list(plan.stops.all().order_by('order_index'))
        delayed_index = delayed_stop.order_index
        
        time_delta = timedelta(minutes=delta_min)
        
        for stop in all_stops[delayed_index + 1:]:
            stop.start_time_utc += time_delta
            stop.save()
        
        plan.end_time_utc += time_delta
        
        from .utils.fatigue_calculator import FatigueCalculator
        fatigue_calc = FatigueCalculator()
        
        legs = list(plan.legs.all().order_by('from_stop__order_index'))
        
        fatigue_score = fatigue_calc.calculate_fatigue_score(
            stops=all_stops,
            current_stop_index=delayed_index,
            legs=legs
        )
        
        fatigue_level = fatigue_calc.should_adapt_plan(fatigue_score)
        
        if fatigue_level:
            logger.info(f"😓 Fatigue detected ({fatigue_score}/100) - adapting remaining legs")
            
            remaining_legs = [leg for leg in legs if leg.from_stop.order_index >= delayed_index]
            
            for leg in remaining_legs:
                adaptation = fatigue_calc.adapt_next_leg(leg, fatigue_level)
                
                if adaptation:
                    leg.recommended_mode = adaptation['recommended_mode']
                    leg.recommended_duration_sec = adaptation['recommended_duration_sec']
                    leg.recommended_distance_m = adaptation['recommended_distance_m']
                    leg.recommended_reason = adaptation['recommended_reason']
                    leg.save()
                    
                    logger.info(f"READY Adapted leg: {leg.from_stop.name} → {leg.to_stop.name}")
        
        new_end = plan.end_time_utc
        inputs_end = datetime.fromisoformat(plan.inputs_json.get('end_time'))
        
        if new_end > inputs_end:
            optional_stops = [
                s for s in all_stops[delayed_index + 1:]
                if s.priority == 'optional'
            ]
            
            for stop in optional_stops:
                logger.info(f" Removing optional stop: {stop.name}")
                stop.delete()
                plan.end_time_utc -= timedelta(minutes=stop.duration_min)
        
        plan.status = 'ready'
        plan.save()
        
        logger.info(f"READY Replan complete for plan {plan_id}")
        
    except Exception as e:
        logger.error(f"❌ Replan task failed: {e}", exc_info=True)
        try:
            plan = Plan.objects.get(id=plan_id)
            plan.status = 'failed'
            plan.save()
        except:
            pass


@shared_task(bind=True)
def undo_swap_task(self, plan_id: str, stop_id: str):
    """
    Undo a previous swap and restore original place
    """
    try:
        plan = Plan.objects.get(id=plan_id)
        stop = Stop.objects.get(id=stop_id, plan=plan)
        
        logger.info(f"↩️ Undoing swap for stop {stop.name} in plan {plan_id}")
        
        if not stop.previous_stop_data:
            logger.error("❌ No previous stop data to restore")
            plan.status = 'failed'
            plan.save()
            return
        
        previous = stop.previous_stop_data
        
        stop_index = stop.order_index
        all_stops = list(plan.stops.all().order_by('order_index'))
        
        prev_stop = all_stops[stop_index - 1] if stop_index > 0 else None
        next_stop = all_stops[stop_index + 1] if stop_index < len(all_stops) - 1 else None
        
        # Restore previous state
        stop.place_id = previous['place_id']
        stop.name = previous['name']
        stop.lat = previous['lat']
        stop.lng = previous['lng']
        stop.category = previous['category']
        stop.tags = previous['tags']
        stop.rating = previous['rating']
        stop.price_level = previous['price_level']
        stop.is_indoor = previous['is_indoor']
        stop.reason_short = previous['reason_short']
        stop.ai_reasoning = previous['ai_reasoning']
        
        stop.previous_stop_data = None
        stop.swapped_at = None
        stop.swap_reason = ''
        
        stop.save()
        
        logger.info(f"READY Stop restored: {stop.name}")
        
        from .providers.google_directions import GoogleDirectionsProvider
        from .utils.mode_recommendation import ModeRecommendationEngine
        
        directions_provider = GoogleDirectionsProvider()
        mode_engine = ModeRecommendationEngine()
        inputs = plan.inputs_json or {}
        
        if prev_stop:
            logger.info(f"SWAP -Recalculating leg: {prev_stop.name} → {stop.name}")
            
            Leg.objects.filter(plan=plan, from_stop=prev_stop, to_stop=stop).delete()
            
            origin = (float(prev_stop.lat), float(prev_stop.lng))
            destination = (float(stop.lat), float(stop.lng))
            
            modes_data = {}
            for mode in ['walk', 'bike', 'drive']:
                try:
                    result = directions_provider.get_directions(origin=origin, destination=destination, mode=mode)
                    modes_data[mode] = result
                except Exception as e:
                    logger.error(f"Directions failed for {mode}: {e}")
            
            recommendation = mode_engine.recommend_mode(
                modes_data=modes_data,
                energy=inputs.get('energy', 2),
                weather=plan.weather_snapshot_json or {},
                fatigue_score=0,
                avoid_constraints=inputs.get('avoid', [])
            )
            
            Leg.objects.create(
                plan=plan,
                from_stop=prev_stop,
                to_stop=stop,
                modes_json=modes_data,
                recommended_mode=recommendation['mode'],
                recommended_duration_sec=modes_data.get(recommendation['mode'], {}).get('duration_sec', 0),
                recommended_distance_m=modes_data.get(recommendation['mode'], {}).get('distance_m', 0),
                recommended_reason=recommendation['reason'],
                ai_pick_reason=recommendation['reason']
            )
        
        if next_stop:
            logger.info(f"SWAP -Recalculating leg: {stop.name} → {next_stop.name}")
            
            Leg.objects.filter(plan=plan, from_stop=stop, to_stop=next_stop).delete()
            
            origin = (float(stop.lat), float(stop.lng))
            destination = (float(next_stop.lat), float(next_stop.lng))
            
            modes_data = {}
            for mode in ['walk', 'bike', 'drive']:
                try:
                    result = directions_provider.get_directions(origin=origin, destination=destination, mode=mode)
                    modes_data[mode] = result
                except Exception as e:
                    logger.error(f"Directions failed for {mode}: {e}")
            
            recommendation = mode_engine.recommend_mode(
                modes_data=modes_data,
                energy=inputs.get('energy', 2),
                weather=plan.weather_snapshot_json or {},
                fatigue_score=0,
                avoid_constraints=inputs.get('avoid', [])
            )
            
            Leg.objects.create(
                plan=plan,
                from_stop=stop,
                to_stop=next_stop,
                modes_json=modes_data,
                recommended_mode=recommendation['mode'],
                recommended_duration_sec=modes_data.get(recommendation['mode'], {}).get('duration_sec', 0),
                recommended_distance_m=modes_data.get(recommendation['mode'], {}).get('distance_m', 0),
                recommended_reason=recommendation['reason'],
                ai_pick_reason=recommendation['reason']
            )
        
        plan.swap_count = max(0, plan.swap_count - 1)
        plan.status = 'ready'
        plan.save()
        
        logger.info(f"READY Undo complete for plan {plan_id}")
        
    except Exception as e:
        logger.error(f"❌ Undo task failed: {e}", exc_info=True)
        try:
            plan = Plan.objects.get(id=plan_id)
            plan.status = 'failed'
            plan.save()
        except:
            pass


def _determine_categories(mode, mood):
    """Determine place categories based on mode and mood"""
    
    base_categories = {
        'travel': ['landmark', 'museum', 'park', 'cafe', 'restaurant', 'viewpoint'],
        'date': ['restaurant', 'cafe', 'bar', 'park', 'dessert', 'activity'],
        'friends': ['restaurant', 'bar', 'activity', 'cafe', 'entertainment'],
        'solo': ['cafe', 'bookstore', 'park', 'museum', 'restaurant'],
        'occasion': ['restaurant', 'activity', 'entertainment', 'landmark']
    }
    
    categories = base_categories.get(mode, ['restaurant', 'cafe', 'park'])
    
    if mood == 'cozy':
        categories = ['cafe', 'restaurant', 'bookstore', 'park']
    elif mood == 'fun':
        categories = ['activity', 'entertainment', 'bar', 'restaurant']
    elif mood == 'curious':
        categories = ['museum', 'landmark', 'cafe', 'bookstore']
    elif mood == 'memorable':
        categories = ['landmark', 'restaurant', 'viewpoint', 'activity']
    elif mood == 'surprise':
        categories = ['activity', 'cafe', 'landmark', 'entertainment']
    
    return categories[:6]