from datetime import datetime


def clean_filename(text):
    if not text:
        return ""
    filename = "".join(c for c in text if c.isalnum() or c in (' ', '-', '_')).rstrip()
    return filename[:50]

def generate_filename(title, index):
    clean_title = clean_filename(title).replace(' ', '_')[:30]
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"DOM_{clean_title}_{index+1:02d}_{timestamp}.pdf"
