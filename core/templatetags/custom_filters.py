from django import template

register = template.Library()

@register.filter
def div(value, arg):
    """Divide the value by the argument."""
    try:
        return float(value) / float(arg)
    except (ValueError, ZeroDivisionError):
        return None

@register.filter
def mul(value, arg):
    """Multiply the value by the argument."""
    try:
        return float(value) * float(arg)
    except (ValueError, TypeError):
        return None

@register.filter
def get_item(dictionary, key):
    """Get an item from a dictionary using the key."""
    try:
        return dictionary.get(key)
    except (TypeError, AttributeError):
        return None 

@register.filter
def split(value, arg):
    """Split a string by the given argument."""
    try:
        return value.split(arg)
    except (TypeError, AttributeError):
        return []

@register.filter
def get_all_entries(timetable_by_day):
    """Get all timetable entries from all days."""
    all_entries = []
    for day_entries in timetable_by_day.values():
        all_entries.extend(day_entries)
    return all_entries

@register.filter
def get_teachers(timetable_by_day):
    """Get unique teachers from timetable entries."""
    teachers = set()
    for day_entries in timetable_by_day.values():
        for entry in day_entries:
            teachers.add(entry.teacher)
    return list(teachers)

@register.filter
def filter_status(records, status):
    """Filter attendance records by status."""
    try:
        return [record for record in records if record.status == status]
    except (TypeError, AttributeError):
        return []

@register.filter
def file_exists(file_field):
    """Check if a file exists and is accessible."""
    try:
        if file_field and file_field.name:
            # Try to access the file size to check if it exists
            file_field.size
            return True
        return False
    except (FileNotFoundError, OSError):
        return False

@register.filter
def get_unique_time_slots(timetable_by_day):
    """Get unique time slots from timetable entries, sorted by start time."""
    time_slots = set()
    for day_entries in timetable_by_day.values():
        for entry in day_entries:
            # Create a tuple of (start_time, end_time) to represent unique time slots
            time_slots.add((entry.time_slot.start_time, entry.time_slot.end_time))
    
    # Sort time slots by start time
    sorted_time_slots = sorted(list(time_slots), key=lambda ts: ts[0])
    
    # Return a list of tuples (start_time, end_time) representing unique time slots
    return sorted_time_slots