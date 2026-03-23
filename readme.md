# Summary Of the Project 
This project is a Python + Flask implementation. It integrates with the provided patient API, handles unstable API behavior, calculates patient risk scores, generates the required alert groups, and displays the processed results in a dashboard.

# Features Included In The Project

* Fetches, handles and calculates risk scores using Blood Pressure, Temperature and Age of all patient records from a paginated API

* Output Generated :
    high_risk_patients
    fever_patients
    data_quality_issues

* Results are displayed in the dashboard for better analysis.
* To reduce repeated API calls I used cached dashboard data.
* A separate route is provided for the submission of final   assessment payload.  

# Tech Stack 

* Python
* Flask
* Requests
* python-dotenv
* HTML / CSS / JavaScript

# Project Structure

KsenseAssesment/
│
├── app.py
├── README.md
├── .env
└── templates/
    └── dashboard.html

# PLEASE INSTALL THE REQUIRED PACKAGES
  * pip install flask requests python-dotenv
  * flask
  * requests
  * python-dotenv

# TO RUN THE APPLICATION 
  * Create a virtual environment
    python -m venv .venv
  * Activate the virtual environment 
    .venv\Scripts\activate
  * python app.py



