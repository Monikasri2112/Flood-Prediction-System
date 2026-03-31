from flask import Flask, request, jsonify, render_template
import pickle
import numpy as np
import pandas as pd
from datetime import datetime
import os
import threading
import time

app = Flask(__name__)

# Load the ML model
model = None
try:
    # Use 'rb' mode explicitly (it looks like you're already doing this, but double-checking)
    model = pickle.load(open('flood_model_demo.pkl', 'rb'))
    print("Model loaded successfully")
except Exception as e:
    print(f"Error loading model: {e}")

# Data storage for dashboard
predictions_data = []
sensor_data = []
max_data_points = 100  # Limit stored data points

# Simulated flood risk thresholds (adjust based on your model's output)
RISK_THRESHOLDS = {
    "low": 0.3,
    "medium": 0.6,
    "high": 0.8
}

@app.route('/')
def home():
    """Render the dashboard homepage"""
    return render_template('index.html')

@app.route('/predict', methods=['POST'])
def predict():
    """API endpoint to receive sensor data and make predictions"""
    try:
        # Parse incoming JSON data
        data = request.json
        
        # Extract features
        water_level = float(data['water_level'])
        temperature = float(data['temperature'])
        rainfall = float(data['rainfall'])
        
        # Store sensor data for dashboard
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        new_data = {
            'timestamp': timestamp,
            'water_level': water_level,
            'temperature': temperature,
            'rainfall': rainfall
        }
        
        sensor_data.append(new_data)
        if len(sensor_data) > max_data_points:
            sensor_data.pop(0)
        
        # Make prediction if model is loaded
        if model is not None:
            # Prepare features in the format expected by the model
            # Note: Order matters! Match the order used in training
            features = np.array([[water_level, temperature, rainfall]])
            
            # Make prediction
            prediction = int(model.predict(features)[0])  # 0 or 1 for flood occurrence
            
            # Get probability of flood (assuming positive class is index 1)
            prediction_proba = float(model.predict_proba(features)[0][1])
            
            # Determine risk level
            if prediction_proba < RISK_THRESHOLDS["low"]:
                risk_level = "Low"
            elif prediction_proba < RISK_THRESHOLDS["medium"]:
                risk_level = "Medium"
            elif prediction_proba < RISK_THRESHOLDS["high"]:
                risk_level = "High"
            else:
                risk_level = "Severe"
            
            # Store prediction for dashboard
            prediction_record = {
                'timestamp': timestamp,
                'prediction': prediction,
                'probability': prediction_proba,
                'risk_level': risk_level,
                'water_level': water_level,
                'temperature': temperature,
                'rainfall': rainfall
            }
            
            predictions_data.append(prediction_record)
            if len(predictions_data) > max_data_points:
                predictions_data.pop(0)
            
            # Return prediction result
            return jsonify({
                'status': 'success',
                'prediction': prediction,
                'probability': prediction_proba,
                'risk_level': risk_level,
                'flood_occurred': bool(prediction)
            })
        else:
            return jsonify({
                'status': 'error',
                'message': 'Model not loaded'
            }), 500
            
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 400

@app.route('/data')
def get_data():
    """API endpoint to get data for dashboard visualizations"""
    return jsonify({
        'predictions': predictions_data,
        'sensor_data': sensor_data
    })

if __name__ == '__main__':
    # Create templates directory if it doesn't exist
    os.makedirs('templates', exist_ok=True)
    
    # Write the template with explicit encoding
    with open('templates/index.html', 'w', encoding='utf-8') as f:
        f.write('''
<!DOCTYPE html>
<html>
<head>
    <title>Flood Prediction Dashboard</title>
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta charset="UTF-8">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/bootstrap/5.3.0/css/bootstrap.min.css">
    <script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/3.9.1/chart.min.js"></script>
    <style>
        body {
            padding: 20px;
            font-family: Arial, sans-serif;
        }
        .risk-indicator {
            padding: 10px;
            border-radius: 5px;
            text-align: center;
            font-weight: bold;
            color: white;
        }
        .risk-low {
            background-color: #28a745;
        }
        .risk-medium {
            background-color: #ffc107;
            color: black;
        }
        .risk-high {
            background-color: #fd7e14;
        }
        .risk-severe {
            background-color: #dc3545;
        }
        .data-card {
            border-radius: 5px;
            padding: 15px;
            margin-bottom: 20px;
            box-shadow: 0 4px 8px rgba(0,0,0,0.1);
        }
        .chart-container {
            height: 300px;
            margin-bottom: 20px;
        }
        .prediction-badge {
            font-size: 18px;
            padding: 8px 16px;
            border-radius: 20px;
            display: inline-block;
            margin-top: 10px;
        }
        .prediction-yes {
            background-color: #dc3545;
            color: white;
        }
        .prediction-no {
            background-color: #28a745;
            color: white;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1 class="text-center mb-4">Flood Prediction System Dashboard</h1>
        
        <div class="row mb-4">
            <div class="col-md-12">
                <div class="data-card bg-light">
                    <h3 class="text-center">Current Flood Prediction</h3>
                    <div id="prediction-result" class="text-center my-2">
                        <span id="prediction-badge" class="prediction-badge prediction-no">No Flood Predicted</span>
                    </div>
                    <div id="risk-level" class="risk-indicator risk-low">
                        Loading...
                    </div>
                    <div class="text-center mt-3">
                        <p>Last updated: <span id="last-updated">-</span></p>
                    </div>
                </div>
            </div>
        </div>
        
        <div class="row mb-4">
            <div class="col-md-4">
                <div class="data-card bg-light">
                    <h4>Water Level</h4>
                    <h2 id="water-level">-- mm</h2>
                </div>
            </div>
            <div class="col-md-4">
                <div class="data-card bg-light">
                    <h4>Temperature</h4>
                    <h2 id="temperature">-- °C</h2>
                </div>
            </div>
            <div class="col-md-4">
                <div class="data-card bg-light">
                    <h4>Rainfall</h4>
                    <h2 id="rainfall">-- mm</h2>
                </div>
            </div>
        </div>
        
        <div class="row">
            <div class="col-md-6">
                <div class="data-card bg-light">
                    <h3>Sensor Data History</h3>
                    <div class="chart-container">
                        <canvas id="sensorChart"></canvas>
                    </div>
                </div>
            </div>
            <div class="col-md-6">
                <div class="data-card bg-light">
                    <h3>Flood Risk History</h3>
                    <div class="chart-container">
                        <canvas id="riskChart"></canvas>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <script>
        // Initialize charts
        let sensorChart;
        let riskChart;
        
        function initCharts() {
            // Sensor data chart
            const sensorCtx = document.getElementById('sensorChart').getContext('2d');
            sensorChart = new Chart(sensorCtx, {
                type: 'line',
                data: {
                    labels: [],
                    datasets: [
                        {
                            label: 'Water Level (mm)',
                            data: [],
                            borderColor: 'rgb(54, 162, 235)',
                            tension: 0.1,
                            yAxisID: 'y'
                        },
                        {
                            label: 'Temperature (°C)',
                            data: [],
                            borderColor: 'rgb(255, 99, 132)',
                            tension: 0.1,
                            yAxisID: 'y1'
                        },
                        {
                            label: 'Rainfall (mm)',
                            data: [],
                            borderColor: 'rgb(75, 192, 192)',
                            tension: 0.1,
                            yAxisID: 'y'
                        }
                    ]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    scales: {
                        x: {
                            ticks: {
                                maxRotation: 45,
                                minRotation: 45
                            }
                        },
                        y: {
                            type: 'linear',
                            display: true,
                            position: 'left',
                            title: {
                                display: true,
                                text: 'Water Level & Rainfall (mm)'
                            }
                        },
                        y1: {
                            type: 'linear',
                            display: true,
                            position: 'right',
                            title: {
                                display: true,
                                text: 'Temperature (°C)'
                            },
                            grid: {
                                drawOnChartArea: false
                            }
                        }
                    }
                }
            });
            
            // Risk prediction chart
            const riskCtx = document.getElementById('riskChart').getContext('2d');
            riskChart = new Chart(riskCtx, {
                type: 'line',
                data: {
                    labels: [],
                    datasets: [{
                        label: 'Flood Risk Probability',
                        data: [],
                        borderColor: 'rgb(153, 102, 255)',
                        backgroundColor: 'rgba(153, 102, 255, 0.2)',
                        fill: true,
                        tension: 0.1
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    scales: {
                        y: {
                            beginAtZero: true,
                            max: 1,
                            title: {
                                display: true,
                                text: 'Risk Probability'
                            }
                        },
                        x: {
                            ticks: {
                                maxRotation: 45,
                                minRotation: 45
                            }
                        }
                    }
                }
            });
        }
        
        // Update dashboard with latest data
        function updateDashboard() {
            fetch('/data')
                .then(response => response.json())
                .then(data => {
                    if (data.predictions.length > 0) {
                        const latest = data.predictions[data.predictions.length - 1];
                        
                        // Update risk indicator
                        const riskElem = document.getElementById('risk-level');
                        riskElem.textContent = latest.risk_level + ' Risk (' + (latest.probability * 100).toFixed(1) + '%)';
                        riskElem.className = 'risk-indicator risk-' + latest.risk_level.toLowerCase();
                        
                        // Update prediction badge
                        const predictionBadge = document.getElementById('prediction-badge');
                        if (latest.prediction === 1) {
                            predictionBadge.textContent = "Flood Predicted";
                            predictionBadge.className = "prediction-badge prediction-yes";
                        } else {
                            predictionBadge.textContent = "No Flood Predicted";
                            predictionBadge.className = "prediction-badge prediction-no";
                        }
                        
                        // Update sensor readings
                        document.getElementById('water-level').textContent = latest.water_level.toFixed(1) + ' mm';
                        document.getElementById('temperature').textContent = latest.temperature.toFixed(1) + ' °C';
                        document.getElementById('rainfall').textContent = latest.rainfall.toFixed(1) + ' mm';
                        document.getElementById('last-updated').textContent = latest.timestamp;
                        
                        // Update charts
                        updateCharts(data);
                    }
                })
                .catch(error => console.error('Error fetching data:', error));
        }
        
        function updateCharts(data) {
            // Get the last 20 data points (or fewer if not available)
            const numPoints = Math.min(20, data.predictions.length);
            const recentData = data.predictions.slice(-numPoints);
            
            // Update labels (timestamps)
            const labels = recentData.map(item => {
                const date = new Date(item.timestamp);
                return date.toLocaleTimeString();
            });
            
            // Update sensor chart
            sensorChart.data.labels = labels;
            sensorChart.data.datasets[0].data = recentData.map(item => item.water_level);
            sensorChart.data.datasets[1].data = recentData.map(item => item.temperature);
            sensorChart.data.datasets[2].data = recentData.map(item => item.rainfall);
            sensorChart.update();
            
            // Update risk chart
            riskChart.data.labels = labels;
            riskChart.data.datasets[0].data = recentData.map(item => item.probability);
            riskChart.update();
        }
        
        // Initialize on page load
        document.addEventListener('DOMContentLoaded', function() {
            initCharts();
            updateDashboard();
            
            // Refresh data every 15 seconds
            setInterval(updateDashboard, 5000);
        });
    </script>
</body>
</html>
        ''')
    
    # Start the Flask server
    app.run(host='0.0.0.0', port=5000, debug=True)
