"""
Utility functions for handling different file types (PDF, TXT).
Extracts text content and metadata from uploaded documents.
"""

import re
from pathlib import Path
from typing import Tuple, Optional

try:
    import PyPDF2
except ImportError:
    PyPDF2 = None


def extract_text_from_pdf(file_path: str) -> Tuple[str, int]:
    """
    Extract text from PDF file.
    
    Args:
        file_path: Path to PDF file
        
    Returns:
        Tuple of (full_text, page_count)
        
    Raises:
        ValueError: If PyPDF2 not installed or file cannot be read
    """
    if PyPDF2 is None:
        raise ValueError("PyPDF2 not installed. Install via: pip install PyPDF2")
    
    text_content = []
    
    try:
        with open(file_path, 'rb') as pdf_file:
            pdf_reader = PyPDF2.PdfReader(pdf_file)
            num_pages = len(pdf_reader.pages)
            
            # Extract text from each page sequentially
            for page_num, page in enumerate(pdf_reader.pages):
                try:
                    page_text = page.extract_text()
                    if page_text:
                        # Include page delimiter for metadata tracking
                        text_content.append(f"[PAGE {page_num + 1}]\n{page_text}")
                except Exception as e:
                    # Handle corrupted pages gracefully
                    print(f"Warning: Could not extract text from page {page_num + 1}: {e}")
                    continue
            
            full_text = "\n".join(text_content)
            
            # Validate extraction
            if not full_text.strip():
                raise ValueError("No text content extracted from PDF")
            
            return full_text, num_pages
            
    except Exception as e:
        raise ValueError(f"PDF extraction failed: {str(e)}")


def extract_text_from_txt(file_path: str) -> Tuple[str, int]:
    """
    Extract text from TXT file.
    
    Args:
        file_path: Path to TXT file
        
    Returns:
        Tuple of (full_text, page_count) where page_count=1 for TXT
        
    Raises:
        ValueError: If file cannot be read or is empty
    """
    try:
        with open(file_path, 'r', encoding='utf-8') as txt_file:
            text_content = txt_file.read()
            
        # Validate extraction
        if not text_content.strip():
            raise ValueError("TXT file is empty")
        
        # TXT files are single "page"
        return text_content, 1
        
    except UnicodeDecodeError:
        # Fallback to latin-1 encoding if UTF-8 fails
        try:
            with open(file_path, 'r', encoding='latin-1') as txt_file:
                text_content = txt_file.read()
            return text_content, 1
        except Exception as e:
            raise ValueError(f"TXT file encoding error: {str(e)}")
    except Exception as e:
        raise ValueError(f"TXT extraction failed: {str(e)}")


def clean_text(text: str) -> str:
    """
    Clean extracted text by removing extra whitespace and formatting artifacts.
    
    Args:
        text: Raw extracted text
        
    Returns:
        Cleaned text
    """
    # Remove multiple consecutive newlines
    text = re.sub(r'\n\s*\n+', '\n\n', text)
    
    # Remove multiple spaces (but preserve newlines)
    text = re.sub(r'[ \t]+', ' ', text)
    
    # Strip leading/trailing whitespace
    text = text.strip()
    
    return text


def extract_document_text(file_path: str, file_name: str) -> Tuple[str, int, str]:
    """
    Main function to extract text from any supported file type.
    
    Args:
        file_path: Full path to uploaded file
        file_name: Original file name with extension
        
    Returns:
        Tuple of (text_content, page_count, extraction_status)
        
    Raises:
        ValueError: If file type not supported or extraction fails
    """
    file_ext = Path(file_name).suffix.lower()
    
    if file_ext == '.pdf':
        text, pages = extract_text_from_pdf(file_path)
    elif file_ext == '.txt':
        text, pages = extract_text_from_txt(file_path)
    else:
        raise ValueError(f"Unsupported file type: {file_ext}. Supported: .pdf, .txt")
    
    # Clean the extracted text
    text = clean_text(text)
    
    return text, pages, f"Successfully extracted text from {file_name}"
