from django.shortcuts import render
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
import requests
import time
import random
from datetime import datetime
from concurrent import futures

executor = futures.ThreadPoolExecutor(max_workers=1)

EFFICIENCY = 0.9
NIGHT_TIME_MULTIPLIER = 1.3
NIGHT_START_HOUR = 22
NIGHT_END_HOUR = 6

def get_time_multiplier(start_time_str):
    try:
        start_time = datetime.fromisoformat(start_time_str.replace('Z', '+00:00'))
        hour = start_time.hour
        
        # Ночное время: с 22:00 до 06:00
        if hour >= NIGHT_START_HOUR or hour < NIGHT_END_HOUR:
            return NIGHT_TIME_MULTIPLIER
        return 1.0  # Дневное время
    except:
        return 1.0

def calculate_charging_price(request_data):
    print(f"Starting calculation for app_{request_data['application_id']}_tariff_{request_data['tariff_id']}")
    
    # Имитация долгой обработки (5-10 секунд)
    processing_time = random.uniform(5, 10)
    time.sleep(processing_time)

    battery_capacity = request_data['battery_capacity']
    current_percent = request_data['current_percent']
    tariff_power = request_data['tariff_power']
    price_per_hour = request_data['price_per_hour']
    start_time = request_data['start_time']

    charge_needed_kwh = (100 - current_percent) * battery_capacity / 100
    charging_time_hours = charge_needed_kwh / (tariff_power * EFFICIENCY)

    time_multiplier = get_time_multiplier(start_time)

    total_cost = charging_time_hours * price_per_hour * time_multiplier
    
    result = {
        "application_id": request_data['application_id'],
        "tariff_id": request_data['tariff_id'],
        "estimated_time": round(charging_time_hours, 2),
        "calculated_price": round(total_cost, 2),
    }
    
    print(f"Calculation completed: {result}")
    return result

def send_callback(task):
    try:
        result = task.result()

        response = requests.put(
            "http://localhost:8080/api/chargingApplications/calculation",
            json=result,
            headers={"X-Auth-Token": "async123charging", "Content-Type": "application/json"},
            timeout=10
        )
        
        if response.status_code == 200:
            print(f"Result sent successfully for app_{result['application_id']}_tariff_{result['tariff_id']}")
        else:
            print(f"Failed to send result: {response.status_code} - {response.text}")
            
    except Exception as e:
        print(f"Error in callback: {str(e)}")

@api_view(['POST'])
def calculate(request):
    required_fields = ['application_id', 'tariff_id', 'battery_capacity', 
                      'current_percent', 'tariff_power', 'price_per_hour', 'start_time']
    
    missing_fields = [field for field in required_fields if field not in request.data]
    if missing_fields:
        return Response(
            {"error": f"Missing required fields: {missing_fields}"},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    try:
        application_id = request.data["application_id"]
        tariff_id = request.data["tariff_id"]
        
        print(f"Received calculation request for app_{application_id}_tariff_{tariff_id}")
        
        # Запускаем асинхронный расчет
        task = executor.submit(calculate_charging_price, request.data)
        task.add_done_callback(send_callback)
        
        return Response({
            "status": "processing",
            "message": "Calculation started successfully",
            "application_id": application_id,
            "tariff_id": tariff_id,
            "estimated_time": "5-10 seconds"
        }, status=status.HTTP_202_ACCEPTED)
        
    except Exception as e:
        print(f"Error starting calculation: {str(e)}")
        return Response(
            {"error": f"Failed to start calculation: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )