"""Industrial sensor data simulator."""

import random
from datetime import datetime
from typing import Dict, List
from data.plant import DEVICES, line_for_device
from utils.config import settings
from utils.logger import logger


class DeviceSimulator:

    def __init__(self):
        self.devices = [dict(device) for device in DEVICES]
        self.anomaly_states = {}
    
    def _generate_normal_reading(self, device: Dict) -> Dict:
        return {
            "device_id": device["id"],
            "device_type": device["type"],
            "timestamp": datetime.utcnow(),
            "temperature": device["base_temp"] + random.uniform(-5, 5),
            "vibration": device["base_vibration"] + random.uniform(-0.5, 0.5),
            "current": device["base_current"] + random.uniform(-10, 10),
            "pressure": device["base_pressure"] + random.uniform(-0.5, 0.5),
        }
    
    def _generate_anomaly_reading(self, device: Dict, anomaly_type: str) -> Dict:
        base_reading = self._generate_normal_reading(device)
        
        if anomaly_type == "cooling_failure":
            # Temperature continuously increases
            base_reading["temperature"] = device["base_temp"] + random.uniform(20, 40)
            base_reading["current"] = device["base_current"] + random.uniform(10, 30)
        
        elif anomaly_type == "bearing_wear":
            # Vibration suddenly increases
            base_reading["vibration"] = device["base_vibration"] + random.uniform(4, 7)
            base_reading["temperature"] = device["base_temp"] + random.uniform(10, 20)
        
        elif anomaly_type == "overload":
            # Current fluctuates
            base_reading["current"] = device["base_current"] + random.uniform(50, 100)
            base_reading["temperature"] = device["base_temp"] + random.uniform(15, 25)
            base_reading["vibration"] = device["base_vibration"] + random.uniform(2, 4)
        
        elif anomaly_type == "leakage":
            # Pressure drops
            base_reading["pressure"] = device["base_pressure"] - random.uniform(2, 4)
            base_reading["vibration"] = device["base_vibration"] + random.uniform(1, 2)
        
        elif anomaly_type == "multi_fault":
            # Multiple parameters anomalous (high risk)
            base_reading["temperature"] = device["base_temp"] + random.uniform(30, 50)
            base_reading["vibration"] = device["base_vibration"] + random.uniform(5, 8)
            base_reading["current"] = device["base_current"] + random.uniform(60, 120)
            base_reading["pressure"] = device["base_pressure"] - random.uniform(1, 3)
        
        return base_reading
    
    def generate_sensor_data(self, recovered_devices=None, energy_recovered_devices=None) -> List[Dict]:
        sensor_data = []
        recovered = set(recovered_devices or [])
        energy_recovered = set(energy_recovered_devices or [])
        
        for device in self.devices:
            device_id = device["id"]

            if device_id in recovered:
                self.anomaly_states.pop(device_id, None)
                reading = self._generate_normal_reading(device)
                logger.info(f"Recovery sample for {device_id}")
            elif random.random() < settings.anomaly_probability:
                anomaly_type = random.choice([
                    "cooling_failure",
                    "bearing_wear",
                    "overload",
                    "leakage",
                    "multi_fault"
                ])
                self.anomaly_states[device_id] = anomaly_type
                reading = self._generate_anomaly_reading(device, anomaly_type)
                logger.info(f"Generated anomaly for {device_id}: {anomaly_type}")
            else:
                if device_id in self.anomaly_states:
                    del self.anomaly_states[device_id]
                reading = self._generate_normal_reading(device)

            if device_id in energy_recovered:
                reading["current"] = device["base_current"]
            
            sensor_data.append(reading)
        
        return sensor_data
    
    def get_device_list(self) -> List[Dict]:
        devices = []
        for device in self.devices:
            line = line_for_device(device["id"])
            devices.append({
                "device_id": device["id"],
                "device_name": device["name"],
                "device_type": device["type"],
                "workshop": line["workshop"] if line else "",
                "line_name": line["name"] if line else "",
                "status": "无数据",
            })
        return devices


simulator = DeviceSimulator()
