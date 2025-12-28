import numpy as np
from sklearn.cluster import DBSCAN
from math import radians, cos, sin, asin, sqrt
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)


def haversine_distance(coord1: Dict, coord2: Dict) -> float:
    """
    Calculate distance between two lat/lng points in meters
    """
    lat1, lon1 = float(coord1['lat']), float(coord1['lng'])
    lat2, lon2 = float(coord2['lat']), float(coord2['lng'])
    
    lon1, lat1, lon2, lat2 = map(radians, [lon1, lat1, lon2, lat2])
    
    dlon = lon2 - lon1
    dlat = lat2 - lat1
    a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
    c = 2 * asin(sqrt(a))
    
    r = 6371000
    return c * r


class SpatialRouteOptimizer:
    """
    Multi-phase route optimizer to prevent zig-zagging
    """
    
    def __init__(self, user_inputs: Dict):
        self.inputs = user_inputs
        self.energy_rules = self._get_energy_rules()
        self.social_rules = self._get_social_rules()
        self.friction_rules = self._get_friction_rules()
        self.budget_rules = self._get_budget_rules()
    
    def _get_energy_rules(self) -> Dict:
        energy_map = {
            0: {
                'walking_max': 500,
                'duration_per_stop': 75,
                'stop_count_multiplier': 0.5
            },
            1: {
                'walking_max': 800,
                'duration_per_stop': 60,
                'stop_count_multiplier': 0.75
            },
            2: {
                'walking_max': 1200,
                'duration_per_stop': 45,
                'stop_count_multiplier': 1.0
            },
            3: {
                'walking_max': 2000,
                'duration_per_stop': 30,
                'stop_count_multiplier': 1.5
            },
        }
        return energy_map.get(self.inputs.get('energy', 2), energy_map[2])
    
    def _get_social_rules(self) -> Dict:
        social_map = {
            0: {'crowd_tolerance': 2},
            1: {'crowd_tolerance': 3},
            2: {'crowd_tolerance': 4},
            3: {'crowd_tolerance': 5},
        }
        return social_map.get(self.inputs.get('social', 1), social_map[1])
    
    def _get_friction_rules(self) -> Dict:
        friction_map = {
            0: {'queue_max': 1},
            1: {'queue_max': 2},
            2: {'queue_max': 3},
            3: {'queue_max': 5},
        }
        return friction_map.get(self.inputs.get('friction_tolerance', 2), friction_map[2])
    
    def _get_budget_rules(self) -> Dict:
        budget_map = {
            'cheap': {'price_max': 1},
            'normal': {'price_max': 2},
            'treat_myself': {'price_max': 4},
        }
        return budget_map.get(self.inputs.get('budget', 'normal'), budget_map['normal'])
    
    def cluster_candidates(self, candidates: List[Dict]) -> Dict[int, Dict]:
        """
        Phase 2: Spatial clustering using DBSCAN
        Groups venues into geographic clusters to prevent backtracking
        """
        if len(candidates) < 2:
            if len(candidates) == 1:
                return {
                    0: {
                        'id': 0,
                        'candidates': candidates,
                        'center': {'lat': candidates[0]['lat'], 'lng': candidates[0]['lng']},
                        'radius': 0,
                        'name': 'Single Location'
                    }
                }
            return {}
        
        coords = np.array([[float(c['lat']), float(c['lng'])] for c in candidates])
        
        epsilon_km = self.energy_rules['walking_max'] / 1000 * 1.5
        epsilon_deg = epsilon_km / 111.0
        
        coords_rad = np.radians(coords)
        db = DBSCAN(eps=epsilon_deg, min_samples=2, metric='haversine')
        labels = db.fit_predict(coords_rad)
        
        clusters = {}
        outliers = []
        
        for idx, label in enumerate(labels):
            if label == -1:
                outliers.append(candidates[idx])
                continue
            
            if label not in clusters:
                clusters[label] = {
                    'id': label,
                    'candidates': [],
                    'center': None,
                    'radius': 0,
                    'name': f'Area {label + 1}'
                }
            
            clusters[label]['candidates'].append(candidates[idx])
        
        for cluster_id, cluster in clusters.items():
            lats = [float(c['lat']) for c in cluster['candidates']]
            lngs = [float(c['lng']) for c in cluster['candidates']]
            
            cluster['center'] = {
                'lat': float(np.mean(lats)),
                'lng': float(np.mean(lngs))
            }
            
            if len(cluster['candidates']) > 1:
                cluster['radius'] = max([
                    haversine_distance(
                        cluster['center'],
                        {'lat': c['lat'], 'lng': c['lng']}
                    )
                    for c in cluster['candidates']
                ])
            else:
                cluster['radius'] = 0
        
        logger.info(f"Created {len(clusters)} clusters, {len(outliers)} outliers")
        
        return clusters
    
    def select_clusters(
        self,
        clusters: Dict[int, Dict],
        start_location: Dict
    ) -> List[Dict]:
        """
        Phase 3: Select 1-2 clusters with no backtracking
        Ensures route flows in one direction
        """
        if not clusters:
            return []
        
        cluster_list = list(clusters.values())
        
        for cluster in cluster_list:
            cluster['distance_from_start'] = haversine_distance(
                start_location,
                cluster['center']
            )
            cluster['candidate_count'] = len(cluster['candidates'])
        
        cluster_list.sort(key=lambda c: c['distance_from_start'])
        
        duration_hours = self.inputs.get('duration_hours', 4)
        
        if duration_hours < 3:
            max_clusters = 1
        elif duration_hours < 5:
            max_clusters = 2
        else:
            max_clusters = 2 if self.inputs.get('energy', 2) < 2 else 3
        
        selected = [cluster_list[0]]
        
        logger.info(f"Starting with cluster {selected[0]['id']} ({selected[0]['candidate_count']} candidates)")
        
        if max_clusters > 1 and len(cluster_list) > 1:
            first_center = selected[0]['center']
            
            candidates_for_next = []
            
            for cluster in cluster_list[1:]:
                vec1_lat = first_center['lat'] - start_location['lat']
                vec1_lng = first_center['lng'] - start_location['lng']
                
                vec2_lat = cluster['center']['lat'] - first_center['lat']
                vec2_lng = cluster['center']['lng'] - first_center['lng']
                
                dot_product = vec1_lat * vec2_lat + vec1_lng * vec2_lng
                
                distance_to_cluster = haversine_distance(start_location, cluster['center'])
                distance_to_first = selected[0]['distance_from_start']
                
                if dot_product >= -0.1 and distance_to_cluster >= distance_to_first * 0.7:
                    score = dot_product + (cluster['candidate_count'] / 10)
                    candidates_for_next.append({
                        'cluster': cluster,
                        'score': score
                    })
            
            if candidates_for_next:
                candidates_for_next.sort(key=lambda x: x['score'], reverse=True)
                second_cluster = candidates_for_next[0]['cluster']
                selected.append(second_cluster)
                logger.info(f"Added cluster {second_cluster['id']} ({second_cluster['candidate_count']} candidates)")
        
        return selected
    
    def optimize_stop_order(
        self,
        stops: List[Dict],
        clusters: List[Dict]
    ) -> List[Dict]:
        """
        Phase 5: TSP-light optimization within clusters
        Orders stops to minimize backtracking
        """
        if not stops:
            return []
        
        optimized = []
        current_loc = self.inputs.get('current_location')
        
        if not current_loc and stops:
            current_loc = stops[0].get('location', {
                'lat': stops[0]['place']['lat'],
                'lng': stops[0]['place']['lng']
            })
        
        for cluster in clusters:
            cluster_stops = [
                s for s in stops
                if s.get('cluster_id') == cluster['id']
            ]
            
            if not cluster_stops:
                continue
            
            remaining = cluster_stops.copy()
            
            while remaining:
                distances = []
                
                for stop in remaining:
                    stop_loc = stop.get('location', {
                        'lat': stop['place']['lat'],
                        'lng': stop['place']['lng']
                    })
                    
                    dist = haversine_distance(current_loc, stop_loc)
                    
                    if len(optimized) >= 2:
                        prev_prev_loc = optimized[-2].get('location', {
                            'lat': optimized[-2]['place']['lat'],
                            'lng': optimized[-2]['place']['lng']
                        })
                        
                        backtrack_dist = haversine_distance(stop_loc, prev_prev_loc)
                        
                        if backtrack_dist < dist * 0.7:
                            dist *= 1.5
                    
                    distances.append((stop, dist))
                
                distances.sort(key=lambda x: x[1])
                next_stop = distances[0][0]
                
                optimized.append(next_stop)
                remaining.remove(next_stop)
                
                current_loc = next_stop.get('location', {
                    'lat': next_stop['place']['lat'],
                    'lng': next_stop['place']['lng']
                })
        
        return optimized
    
    def calculate_route_score(self, route: List[Dict]) -> float:
        """
        Phase 6: Validate route quality
        Returns score 0-100
        """
        if len(route) < 2:
            return 100.0
        
        score = 100.0
        total_dist = 0
        backtrack_count = 0
        max_single_leg = 0
        
        for i in range(len(route) - 1):
            loc1 = route[i].get('location', {
                'lat': route[i]['place']['lat'],
                'lng': route[i]['place']['lng']
            })
            loc2 = route[i+1].get('location', {
                'lat': route[i+1]['place']['lat'],
                'lng': route[i+1]['place']['lng']
            })
            
            leg_dist = haversine_distance(loc1, loc2)
            total_dist += leg_dist
            max_single_leg = max(max_single_leg, leg_dist)
            
            if i < len(route) - 2:
                loc3 = route[i+2].get('location', {
                    'lat': route[i+2]['place']['lat'],
                    'lng': route[i+2]['place']['lng']
                })
                
                dist_to_next_next = haversine_distance(loc1, loc3)
                
                if dist_to_next_next < leg_dist * 0.75:
                    backtrack_count += 1
                    logger.warning(f"Backtrack detected: stop {i} to {i+2} is closer than {i} to {i+1}")
        
        score -= backtrack_count * 25
        score -= (total_dist / 1000) * 2
        score -= max(0, (max_single_leg / 1000 - 2) * 10)
        
        cluster_ids = [s.get('cluster_id') for s in route]
        cluster_switches = sum(
            1 for i in range(len(cluster_ids)-1)
            if cluster_ids[i] != cluster_ids[i+1]
        )
        score -= cluster_switches * 5
        
        final_score = max(0.0, min(100.0, score))
        
        logger.info(f"Route score: {final_score:.1f} (backtracks: {backtrack_count}, total: {total_dist/1000:.1f}km)")
        
        return final_score