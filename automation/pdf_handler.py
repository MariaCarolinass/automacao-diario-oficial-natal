import time, os
import requests
from .utils import generate_filename

class PDFHandler:
    
    def __init__(self, driver, download_dir):
        self.driver = driver
        self.download_dir = download_dir

    def download_pdf(self, pdf_info, index):
        try:
            print(f"Baixando ({index + 1}): {pdf_info['title']}")

            old_files = list(self.download_dir.glob("dom_*.pdf"))

            if 'element' in pdf_info:
                self.driver.execute_script("arguments[0].click();", pdf_info['element'])
                
                max_wait = 15
                waited = 0
                
                while waited < max_wait:
                    time.sleep(1)
                    waited += 1
                    
                    new_files = list(self.download_dir.glob("*.pdf"))
                    downloaded = [f for f in new_files if f not in old_files]
                    
                    if downloaded:
                        latest_file = max(downloaded, key=os.path.getctime)
                        part_files = list(self.download_dir.glob("*.part"))

                        if not part_files and latest_file.stat().st_size > 0:
                            new_name = generate_filename(pdf_info['title'], index)
                            new_path = self.download_dir / new_name
                            
                            if latest_file != new_path:
                                latest_file.rename(new_path)
                            
                            print(f"Download concluído: {new_path.name}")
                            return str(new_path)
            else:
                response = requests.get(pdf_info['url'], stream=True, timeout=30)
                if response.status_code == 200:
                    filename = generate_filename(pdf_info['title'], index)
                    filepath = self.download_dir / filename
                    
                    with open(filepath, 'wb') as f:
                        for chunk in response.iter_content(chunk_size=8192):
                            f.write(chunk)
                    
                    print(f"Download direto concluído: {filename}")
                    return str(filepath)
        except Exception as e:
            print(f"Erro ao baixar {pdf_info['title']}: {e}")
        return None
