import json
import logging
from typing import Dict, List, Any
from datetime import datetime
from django.utils.dateparse import parse_datetime

logger = logging.getLogger(__name__)


class LLMPlannerService:
    """
    Service for generating itineraries using LLM
    """
    
    def __init__(self):
        from django.conf import settings
        
        self.provider = settings.LLM_PROVIDER
        
        if self.provider == 'openai':
            import openai
            self.client = openai.OpenAI(api_key=settings.OPENAI_API_KEY)
            self.model = settings.OPENAI_MODEL
        else:
            raise ValueError(f"Unsupported LLM provider: {self.provider}")
    
    def generate_itinerary(
        self,
        inputs: Dict[str, Any],
        candidates: List[Dict[str, Any]],
        weather: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Generate an itinerary using LLM
        
        Returns:
            {
                'stops': [
                    {
                        'place_id': str,
                        'category': str,
                        'duration_min': int,
                        'priority': str,
                        'reason': str,
                        'tags': List[str]
                    }
                ]
            }
        """
        
        logger.info(f"Generating itinerary with {len(candidates)} candidates")
        
        prompt = self._build_prompt(inputs, candidates, weather)
        
        logger.debug(f"Prompt length: {len(prompt)} chars")
        
        try:
            if self.provider == 'openai':
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {
                            "role": "system",
                            "content": "You are an expert local travel planner. You create perfect itineraries by selecting from a curated list of places. You MUST use exact place_ids from the provided list."
                        },
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ],
                    temperature=0.7,
                    max_tokens=2000,
                    response_format={"type": "json_object"}
                )
                
                content = response.choices[0].message.content
                
                logger.debug(f"LLM response: {content[:200]}...")
                
                result = json.loads(content)
                
                # Validate response structure
                if 'stops' not in result:
                    logger.error("LLM response missing 'stops' key")
                    return {'stops': []}
                
                # Log proposed place_ids
                proposed_ids = [s.get('place_id') for s in result['stops']]
                logger.info(f"LLM proposed {len(proposed_ids)} stops: {proposed_ids}")
                
                return result
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM response as JSON: {e}")
            return {'stops': []}
        
        except Exception as e:
            logger.error(f"LLM generation failed: {e}", exc_info=True)
            return {'stops': []}
    
    def _build_prompt(
        self,
        inputs: Dict[str, Any],
        candidates: List[Dict[str, Any]],
        weather: Dict[str, Any]
    ) -> str:
        """Build the prompt for LLM with cluster awareness"""
        
        mode = inputs.get('mode', 'travel')
        mood = inputs.get('mood', 'curious')
        energy = inputs.get('energy', 2)
        social = inputs.get('social', 2)
        friction_tolerance = inputs.get('friction_tolerance', 2)
        avoid = inputs.get('avoid', [])
        budget = inputs.get('budget', 'normal')
        
        start_time = inputs.get('start_time')
        end_time = inputs.get('end_time')
        
        if isinstance(start_time, str):
            start_time = parse_datetime(start_time)
        if isinstance(end_time, str):
            end_time = parse_datetime(end_time)
        
        duration_hours = (end_time - start_time).total_seconds() / 3600
        
        # CLUSTER INFORMATION
        clusters_info = ""
        if 'clusters' in inputs and inputs['clusters']:
            clusters_info = "\n**SPATIAL CLUSTERS (IMPORTANT):**\n"
            for i, cluster in enumerate(inputs['clusters'], 1):
                cluster_letter = chr(64 + i)
                clusters_info += f"\nCLUSTER {cluster_letter} - {cluster.get('name', f'Area {i}')}:\n"
                clusters_info += f"  Location: {cluster['center']['lat']:.4f}, {cluster['center']['lng']:.4f}\n"
                clusters_info += f"  Contains: {len(cluster['candidates'])} venues\n"
                clusters_info += f"  Radius: {cluster.get('radius', 0):.0f}m\n"
                
                # Show sample venues from cluster
                sample_venues = cluster['candidates'][:3]
                if sample_venues:
                    clusters_info += f"  Examples:\n"
                    for venue in sample_venues:
                        clusters_info += f"    • {venue['name']} ({venue.get('category')})\n"
            
            clusters_info += "\n**CRITICAL ROUTING RULES:**\n"
            clusters_info += "1. Choose 2-4 stops from CLUSTER A first\n"
            clusters_info += "2. If you need more stops, choose from CLUSTER B\n"
            clusters_info += "3. NEVER go back to CLUSTER A after choosing from CLUSTER B\n"
            clusters_info += "4. NEVER alternate between clusters (A→B→A is FORBIDDEN)\n"
            clusters_info += "5. Route must flow in ONE direction only\n\n"
        
        candidate_summary = self._format_candidates(candidates)
        weather_context = self._format_weather(weather)
        
        prompt = f"""You are a local expert planner creating a perfect itinerary.

{clusters_info}

**CRITICAL RULES - READ CAREFULLY:**
1. You can ONLY select places from the candidate list below
2. Each place has a place_id in brackets like [ChIJAbc123...]
3. You MUST copy the EXACT place_id from the brackets - DO NOT invent or modify IDs
4. Respect cluster boundaries - no zig-zagging across the city
5. Return ONLY valid JSON matching the required format

**User Context:**
- Mode: {mode}
- Mood: {mood}
- Energy level: {energy}/3 (0=minimal, 3=high energy)
- Social: {social}/3 (0=alone, 3=social)
- Friction tolerance: {friction_tolerance}/3 (0=seamless, 3=adventure ok)
- Budget: {budget}
- Things to avoid: {', '.join(avoid) if avoid else 'none'}
- Available time: {duration_hours:.1f} hours ({start_time.strftime('%H:%M')} - {end_time.strftime('%H:%M')})

**Weather:**
{weather_context}

{candidate_summary}

**Your Task:**
Create an itinerary by selecting {self._suggest_stop_count(duration_hours, energy)} places from the candidates above.

**VALIDATION CHECKLIST (you must verify these):**
✓ Every place_id is copied EXACTLY from the brackets [...] in the candidate list
✓ All stops are from the same cluster OR flow logically (A→B, never A→B→A)
✓ No backtracking between locations
✓ Durations are realistic (cafes: 30-45min, museums: 60-90min, restaurants: 60-75min)
✓ Times fit within the {duration_hours:.1f} hour window

**Output Format:**
{{
  "stops": [
    {{
      "place_id": "ChIJ...",  // COPY EXACTLY from brackets [...] above
      "category": "cafe",     // From candidate
      "duration_min": 45,     // Realistic time
      "priority": "nice",     // must/nice/optional
      "reason": "Cozy spot perfect for your mood",  // Max 150 chars
      "tags": ["cozy", "local", "quiet"]
    }}
  ]
}}

Remember: The place_id is THE MOST CRITICAL field. Copy it exactly from the brackets!
"""
        
        return prompt
        
    def _format_candidates(self, candidates: List[Dict]) -> str:
            """Format candidates for LLM prompt - SHOWS PLACE_IDS PROMINENTLY"""
            
            if not candidates:
                return "No candidates available."
            
            # Group by cluster
            by_cluster = {}
            for c in candidates:
                cluster_id = c.get('cluster_id', 'other')
                if cluster_id not in by_cluster:
                    by_cluster[cluster_id] = []
                by_cluster[cluster_id].append(c)
            
            lines = []
            lines.append(f"**AVAILABLE PLACES ({len(candidates)} total):**\n")
            lines.append("**IMPORTANT: Copy the place_id from brackets [...] exactly as shown!**\n")
            
            for cluster_id in sorted(by_cluster.keys(), key=lambda x: (x != 'other', x)):
                cluster_candidates = by_cluster[cluster_id]
                
                # Cluster label
                if isinstance(cluster_id, int):
                    cluster_letter = chr(65 + cluster_id)  # A, B, C...
                    cluster_name = cluster_candidates[0].get('cluster_name', f'Area {cluster_letter}')
                    lines.append(f"\n**CLUSTER {cluster_letter}: {cluster_name}** ({len(cluster_candidates)} places):")
                else:
                    lines.append(f"\n**OTHER LOCATIONS** ({len(cluster_candidates)} places):")
                
                for c in cluster_candidates[:20]:  # Limit per cluster to avoid token overflow
                    # READY Safe price indicator
                    price_level = c.get('price_level')
                    if price_level is not None and price_level > 0:
                        price_indicator = '€' * min(price_level, 4)  # Cap at 4
                    else:
                        price_indicator = '€'
                    
                    # READY Safe rating
                    rating = c.get('rating')
                    if rating is not None and rating > 0:
                        rating_str = f"⭐{rating:.1f}"
                    else:
                        rating_str = "⭐N/A"
                    
                    # READY Indoor/outdoor indicator
                    is_indoor = c.get('is_indoor')
                    if is_indoor is True:
                        location_type = "🏠"
                    elif is_indoor is False:
                        location_type = "🌳"
                    else:
                        location_type = "❓"
                    
                    # READY Category
                    category = c.get('category', 'other')
                    
                    lines.append(
                        f"  [{c['place_id']}] {c['name']} "
                        f"({category}) "
                        f"{rating_str} {price_indicator} {location_type}"
                    )
            
            lines.append("\nWARNING -  **CRITICAL REMINDER: Use ONLY the place_ids shown in brackets above!**")
            
            return '\n'.join(lines)
    
    def _format_weather(self, weather: Dict) -> str:
        """Format weather context"""
        
        if not weather:
            return "Weather data unavailable"
        
        condition = weather.get('condition', 'unknown')
        temp = weather.get('temperature', 0)
        
        lines = [
            f"Current weather: {condition}, {temp}°C"
        ]
        
        if 'rain' in condition.lower():
            lines.append("WARNING -  Rain expected - prefer indoor venues or covered areas")
        elif temp > 30:
            lines.append("🌡️ Very hot - prefer air-conditioned venues or shaded areas")
        elif temp < 5:
            lines.append("❄️ Cold weather - prefer indoor venues")
        
        return '\n'.join(lines)
    
    def _suggest_stop_count(self, duration_hours: float, energy: int) -> int:
        """
        Suggest number of stops based on duration and energy
        
        Energy levels:
        0 = Minimal (fewer, longer stops)
        1 = Chill (moderate)
        2 = Active (normal)
        3 = Explorer (more, shorter stops)
        """
        
        base_count = duration_hours * 0.8  # Base: ~1 stop per 1.25 hours
        
        energy_multipliers = {
            0: 0.6,   # 40% fewer stops
            1: 0.8,   # 20% fewer stops
            2: 1.0,   # Normal
            3: 1.3,   # 30% more stops
        }
        
        multiplier = energy_multipliers.get(energy, 1.0)
        count = int(base_count * multiplier)
        
        # Constraints
        count = max(2, min(8, count))  # Between 2-8 stops
        
        logger.info(f"Suggesting {count} stops for {duration_hours:.1f}h with energy={energy}")
        
        return count