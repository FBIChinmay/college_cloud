from django import template

register = template.Library()

@register.filter
def get_item(dictionary, key):
    """Get an item from a dictionary using the key."""
    return dictionary.get(key)

@register.filter
def filter_assignment(submissions, assignment):
    """Filter submissions by assignment."""
    try:
        return submissions.filter(assignment=assignment).first()
    except:
        return None

@register.filter
def filter_section_none(students):
    """Filter students with no section assigned."""
    try:
        return students.filter(section__isnull=True)
    except:
        return students
