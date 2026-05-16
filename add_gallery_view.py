# Script to add gallery view to views.py

# Read the current views.py file
with open('core/views.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Check if gallery view already exists
if 'def gallery(request):' in content:
    print('Gallery view already exists')
else:
    # Find the right place to insert the gallery view
    # Look for the line after the home view function
    home_view_end = content.find("return render(request, 'core/home.html', {'features': features})")
    if home_view_end == -1:
        print('Could not find home view function')
    else:
        # Find the end of the line and the next line
        home_view_end = content.find('\n', home_view_end) + 1
        
        # Create the gallery view function
        gallery_view = """\n\ndef gallery(request):
    \"\"\"Display gallery images\"\"\"
    from .models import GalleryImage
    images = GalleryImage.objects.filter(is_active=True).order_by('-uploaded_at')
    return render(request, 'core/gallery.html', {'images': images})
"""
        
        # Insert the gallery view after the home view
        new_content = content[:home_view_end] + gallery_view + content[home_view_end:]
        
        # Write the new content back to the file
        with open('core/views.py', 'w', encoding='utf-8') as f:
            f.write(new_content)
            
        print('Successfully added gallery view to views.py')