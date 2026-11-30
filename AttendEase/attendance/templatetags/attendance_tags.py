"""
attendance_tags.py - Custom Template Filters for AttendEase.

Project: AttendEase – Student Attendance System
Student: Rachin Manoj Singh (MCA - Sem I)

What is a Template Filter?
  In Django templates, a filter is used with the pipe symbol '|' to format or
  manipulate data directly inside HTML files.
  Standard Django templates cannot look up dictionary values by a dynamic key
  (e.g. dict[key]). This filter enables dictionary lookups in templates!
"""

from django import template

register = template.Library()


@register.filter
def get_item(dictionary, key):
    """
    Template filter to look up a value in a dictionary using a dynamic key.

    Usage in HTML Template:
      {% load attendance_tags %}
      {{ my_dictionary|get_item:dynamic_variable }}

    Parameters:
      dictionary (dict): The dictionary object.
      key: The key to look up.

    Returns:
      The value associated with the key, or None if the key does not exist.
    """
    if dictionary is None:
        return None
    return dictionary.get(key)
