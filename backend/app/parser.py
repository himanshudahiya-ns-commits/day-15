import os
import io
from pathlib import Path
from typing import Tuple, List
import pdfplumber
import fitz  # PyMuPDF
from docx import Document as DocxDocument
import chardet


class DocumentParser:
    """Parse different document formats and extract text"""
    
    @staticmethod
    def detect_encoding(file_path: str) -> str:
        """Detect file encoding for text files"""
        with open(file_path, 'rb') as f:
            result = chardet.detect(f.read())
            return result['encoding'] or 'utf-8'
    
    @staticmethod
    def parse_pdf_plumber(file_path: str) -> List[Tuple[int, str]]:
        """Parse PDF using pdfplumber (better for text extraction)"""
        pages = []
        with pdfplumber.open(file_path) as pdf:
            for i, page in enumerate(pdf.pages, start=1):
                text = page.extract_text() or ""
                if text.strip():
                    pages.append((i, text))
        return pages
    
    @staticmethod
    def parse_pdf_pymupdf(file_path: str) -> List[Tuple[int, str]]:
        """Parse PDF using PyMuPDF (fallback, faster but less accurate)"""
        pages = []
        doc = fitz.open(file_path)
        for i, page in enumerate(doc, start=1):
            text = page.get_text()
            if text.strip():
                pages.append((i, text))
        doc.close()
        return pages
    
    @staticmethod
    def parse_docx(file_path: str) -> List[Tuple[int, str]]:
        """Parse DOCX files"""
        doc = DocxDocument(file_path)
        
        # Group paragraphs into pages (approximate)
        # Real DOCX doesn't have page numbers, so we chunk by paragraphs
        pages = []
        current_page = 1
        current_text = []
        paragraph_count = 0
        
        for para in doc.paragraphs:
            text = para.text.strip()
            if text:
                current_text.append(text)
                paragraph_count += 1
                
                # Approximate page break every 40 paragraphs
                if paragraph_count >= 40:
                    pages.append((current_page, "\n".join(current_text)))
                    current_page += 1
                    current_text = []
                    paragraph_count = 0
        
        # Add remaining text
        if current_text:
            pages.append((current_page, "\n".join(current_text)))
        
        return pages
    
    @staticmethod
    def parse_txt(file_path: str) -> List[Tuple[int, str]]:
        """Parse plain text files"""
        encoding = DocumentParser.detect_encoding(file_path)
        
        with open(file_path, 'r', encoding=encoding, errors='ignore') as f:
            content = f.read()
        
        # Split into chunks (approximate pages)
        # ~3000 characters per "page"
        chunk_size = 3000
        pages = []
        
        for i, start in enumerate(range(0, len(content), chunk_size), start=1):
            chunk = content[start:start + chunk_size]
            if chunk.strip():
                pages.append((i, chunk))
        
        return pages if pages else [(1, content)]
    
    @classmethod
    def parse_document(cls, file_path: str, content_type: str) -> List[Tuple[int, str]]:
        """
        Main parsing function - routes to appropriate parser
        
        Returns:
            List of tuples: (page_number, text_content)
        """
        file_path = str(file_path)
        
        if 'pdf' in content_type.lower() or file_path.endswith('.pdf'):
            try:
                return cls.parse_pdf_plumber(file_path)
            except Exception as e:
                print(f"pdfplumber failed, trying PyMuPDF: {e}")
                return cls.parse_pdf_pymupdf(file_path)
        
        elif 'word' in content_type.lower() or content_type == 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' or file_path.endswith('.docx'):
            return cls.parse_docx(file_path)
        
        elif 'text' in content_type.lower() or file_path.endswith('.txt'):
            return cls.parse_txt(file_path)
        
        else:
            raise ValueError(f"Unsupported content type: {content_type}")
    
    @classmethod
    def get_page_count(cls, file_path: str, content_type: str) -> int:
        """Get total page count without parsing all text"""
        try:
            if 'pdf' in content_type.lower():
                doc = fitz.open(file_path)
                count = len(doc)
                doc.close()
                return count
            else:
                # For other formats, parse and count
                pages = cls.parse_document(file_path, content_type)
                return len(pages)
        except:
            return 0
