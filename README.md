# StockDiary - Investment Tracking Application

[![Review Assignment Due Date](https://classroom.github.com/assets/deadline-readme-button-22041afd0340ce965d47ae6ef1cefeee28c7c493a6346c4f15d667ab976d596c.svg)](https://classroom.github.com/a/cqMWIy-z)
[![Open in Visual Studio Code](https://classroom.github.com/assets/open-in-vscode-2e0aaae1b6195c2367325f4f02e2d04e9abb55f0b24a779b69b11b9e10269abc.svg)](https://classroom.github.com/online_ide?assignment_repo_id=18927645&assignment_repo_type=AssignmentRepo)

## Why I built this app
This app was born from a personal frustration: after leaving my job at BMO, I lost all records of company stock purchases from their pension program. When the stocks transferred to my brokerage, the original purchase prices and history disappeared.

I realized there was no simple way to keep track of what I actually paid for investments across different accounts and brokerages. StockDiary solves this by giving you one place to record your investment purchases, so you always know what you paid. 

## Features

- User authentication with Flask-Login
- Track stock purchases and performance
- Portfolio overview and history 
- Record notes on reasoning behind purchase

## Core Framework
**Flask** – Python web framework  
- Blueprint-based modular design for clean, organized structure

---

## Frontend
- **HTML5** with Jinja2 templating  
- **CSS** with Bootstrap 5.1.3 (responsive design)  
- **JavaScript** for client-side interactivity  
- **Chart.js** for graphs and data visualizations  

---

## Database & Hosting
- **MySQL** – Relational database  
- **PythonAnywhere** – Production hosting with WSGI server  
- File system caching for performance improvements  


---

## Third-Party APIs
- **Yahoo Finance API (yfinance)** – Stock data, history, market stats  
- **Resend API** – Email sending (password resets & verification)

#How to Run Locally on Windows using(VS code)

Follow these steps to set up and run the project on your machine.

---
## 1. Clone the Repository
Using VS Code (recommended):

```
git clone <repo-url>
cd <repo-folder-name>
```
## 2. Create a Virtual Environment
Make sure you are using Python 3.11.

```bash
python3.11 -m venv venv
```

Activate the environment:

```bash
venv\Scripts\activate
```

## 3. Install Dependencies
```bash
pip install -r requirements.txt
```

## 4. Create a .env File
Inside the root project directory, create a file named .env:

```bash
SECRET_KEY=superdupersecret
DB_HOST=localhost
DB_USER=root
DB_PASSWORD=
DB_DATABASE=stock_diary

RESEND_API_KEY=your_resend_api_key_here
```
 IMPORTANT:
You must create an account on Resend.com to obtain your RESEND_API_KEY.

## 5. Run the Application
Navigate to the stockdiary folder and run:

```bash
python main.py
```
Your development server should now be running locally 🎉


Notes: 
- Created locally using xampp with apache and mysql enabled.
- To create admin acount create a normal user by registering.
- then on localhost/myphp you enter the users script and change is_admin to 1
- also to bypass email verification you can change is_verified to 1  


---