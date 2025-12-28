"""
Utility to calculate and track scoring factor contributions
"""

class ScoringBreakdown:
    """
    Tracks individual scoring factors for a candidate stop.
    
    Usage:
        breakdown = ScoringBreakdown()
        breakdown.add('distance_score', 1.2)
        breakdown.add('timing_score', 0.8)
        dominant = breakdown.get_dominant_factor()
    """
    
    def __init__(self):
        self.factors = {}
    
    def add(self, factor_name: str, score: float):
        """Add a scoring factor contribution"""
        self.factors[factor_name] = score
    
    def get_dominant_factor(self) -> tuple[str, float]:
        """
        Returns the factor with highest contribution.
        
        Returns:
            (factor_name, score) or (None, 0.0) if no factors
        """
        if not self.factors:
            return None, 0.0
        
        dominant_factor = max(self.factors.items(), key=lambda x: x[1])
        return dominant_factor
    
    def to_dict(self) -> dict:
        """Serialize to JSON-friendly dict"""
        return dict(self.factors)
    
    def __repr__(self):
        return f"<ScoringBreakdown {self.factors}>"