
import os
import sys
import logging
from pdfminer.high_level import extract_text

# Add project root to path
sys.path.insert(0, r"c:\Users\User\Desktop\Pastas_pessoais\Anderson\Projetos_Python\Nexus Financeiro\patrimonial_control")

from config import settings
from data_sources.drive_reader import DriveReader

def extract_march_text():
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)
    
    # 1. Authenticate
    reader = DriveReader(
        client_secrets_file=settings.GOOGLE_DRIVE['client_secrets_file'],
        credentials_file=settings.GOOGLE_DRIVE['credentials_file'],
        folder_id=settings.GOOGLE_DRIVE['xperformance_folder_id']
    )
    reader.authenticate()
    
    # 2. Get March File
    file_info = reader.get_most_recent_file()
    if not file_info or "2026.03" not in file_info['title']:
        logger.error("Could not find March 2026 file")
        return

    # 3. Download
    temp_path = os.path.join(settings.STORAGE['temp_directory'], "XPerformance_2026_03_temp.pdf")
    reader.download_file(file_info, temp_path)
    
    # 4. Extract Text
    logger.info("Extracting text...")
    text = extract_text(temp_path)
    
    # 5. Save to storage
    output_path = r"c:\Users\User\Desktop\Pastas_pessoais\Anderson\Projetos_Python\Nexus Financeiro\patrimonial_control\storage\march_2026_text.txt"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(text)
    
    logger.info(f"Text saved to {output_path}")

if __name__ == "__main__":
    extract_march_text()
