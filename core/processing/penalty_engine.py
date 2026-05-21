def check_bin_penalties(bins: list[dict], current_time: float) -> list[dict]:
    """
    Checks bins for violations (e.g., overflow for too long, mixed contamination)
    and generates penalty logs.
    """
    penalties = []
    for b in bins:
        # Penalty: Bin over 95% capacity
        if b.get('current_percentage', 0) > 95:
            penalties.append({
                'bin_id': b.get('id', 'unknown'),
                'reason': 'Capacity overflow (Critical level > 95%)',
                'severity': 'high',
                'timestamp': current_time
            })
            
        # Penalty: Waste type contamination
        if b.get('contamination_level', 0) > 0.2:
            penalties.append({
                'bin_id': b.get('id', 'unknown'),
                'reason': 'Waste contamination above 20%',
                'severity': 'medium',
                'timestamp': current_time
            })
            
    return penalties
