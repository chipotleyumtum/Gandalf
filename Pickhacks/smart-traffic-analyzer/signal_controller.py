class TrafficSignalController:
    def __init__(self):
        self.base_green_time = 30

    def update(self, analysis: dict, sensor_counts: dict):
        vehicles    = analysis.get("vehicles", [])
        emergency   = analysis.get("emergency_vehicles", [])
        pedestrians = analysis.get("pedestrians", [])

        has_ambulance = any(e.get("type") == "ambulance" for e in emergency)
        has_cars      = len(vehicles) > 0
        has_peds      = len(pedestrians) > 0

        if has_ambulance or analysis.get("emergency_priority"):
            return {
                "action":      "emergency_clear",
                "light_state": "green",
                "walk_sign":   False,
                "message":     "Emergency vehicle — do not cross",
            }

        # No vehicles: Default is RED light for traffic, WALK for pedestrians
        if not has_cars:
            return {
                "action":      "pedestrian_walk",
                "light_state": "red",
                "walk_sign":   True,
                "message":     "No vehicles — Walk sign active",
            }

        if has_peds and has_cars:
            return {
                "action":      "pedestrian_wait",
                "light_state": "green",
                "walk_sign":   False,
                "message":     "Vehicles present — pedestrians wait",
            }

        density = analysis.get("traffic_density", "medium")
        multiplier = {"low": 0.7, "medium": 1.0, "high": 1.3, "gridlock": 1.5}
        green_time = self.base_green_time * multiplier.get(density, 1.0)
        return {
            "action":      "adaptive",
            "light_state": "green",
            "walk_sign":   False,
            "message":     f"Density: {density} — green: {green_time:.0f}s",
        }
