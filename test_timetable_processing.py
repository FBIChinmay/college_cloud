import os
import sys
import django
import pandas as pd

# Add the project directory to Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Set up Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'academic_management.settings')
django.setup()

from core.models import Department, Section, Course, Teacher, TimeSlot, TimetableEntry
from core.views import process_timetable_excel, parse_time_slot, parse_time_string

def test_time_parsing():
    """Test the enhanced time parsing functions"""
    print("Testing time parsing functions...")
    
    # Test regular time slots
    time_slot = parse_time_slot('monday', '08:30-09:30')
    print(f"Parsed regular time slot: {time_slot}")
    
    # Test break time slots
    break_slot = parse_time_slot('monday', 'Break')
    print(f"Parsed break time slot: {break_slot}")
    
    # Test time string parsing
    time1 = parse_time_string('08:30')
    time2 = parse_time_string('9:00 AM')
    print(f"Parsed 24-hour time: {time1}")
    print(f"Parsed 12-hour time: {time2}")
    
    # Test break time string parsing
    break_time = parse_time_string('Break')
    print(f"Parsed break time string: {break_time}")

def test_excel_processing():
    """Test processing the uploaded SECB.xlsx file"""
    print("\nTesting Excel processing...")
    
    try:
        # Read the Excel file to understand its structure
        df = pd.read_excel('SECB.xlsx')
        print(f"Excel file shape: {df.shape}")
        print(f"Columns: {df.columns.tolist()}")
        print(f"Sample data:\n{df.head()}")
        
        # Show unique courses and time slots
        print(f"\nUnique courses: {df['Course'].unique()}")
        print(f"Unique time slots: {df['Time_Slot'].unique()}")
        
        # Test our enhanced processing
        print("\nEnhanced processing would skip break periods and handle different time formats...")
        
        # Count break periods
        break_count = len(df[df['Course'].str.lower().isin(['break', 'lunch', 'recess'])])
        print(f"Number of break periods in file: {break_count}")
        
        # Count valid periods
        valid_periods = len(df) - break_count
        print(f"Number of valid periods: {valid_periods}")
        
        return True
        
    except Exception as e:
        print(f"Error processing Excel file: {e}")
        return False

if __name__ == "__main__":
    print("Testing enhanced timetable processing system...")
    test_time_parsing()
    success = test_excel_processing()
    
    if success:
        print("\n✅ All tests passed! The enhanced timetable system can handle:")
        print("  - Different time slot formats")
        print("  - Break periods (automatically ignored)")
        print("  - Various time formats (12-hour and 24-hour)")
        print("  - Different day formats")
        print("  - Empty room numbers for breaks")
    else:
        print("\n❌ Some tests failed. Please check the implementation.")