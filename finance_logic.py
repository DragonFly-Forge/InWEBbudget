from datetime import date, datetime
import calendar

def calculate_age(birth_date):
    today = date.today()
    return today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))

def get_budget_summary(income, expense):
    balance = float(income) - float(expense)
    today = date.today()
    _, days_in_month = calendar.monthrange(today.year, today.month)
    days_left = max(days_in_month - today.day + 1, 1)
    daily_limit = max(balance / days_left, 0)
    return {'balance': balance, 'daily_limit': daily_limit}

def get_investment_suggestions(age):
    if age < 25:
        return ["High-Growth Mutual Funds", "Equity Index Funds", "Educational Certifications"]
    elif age < 45:
        return ["Real Estate REITs", "Balanced Mutual Funds", "Term Insurance"]
    return ["Government Bonds", "Gold ETFs", "Fixed Deposits"]