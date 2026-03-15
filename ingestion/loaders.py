"""
Document Loaders for Ingestion Pipeline
Supports PDF, LAS, and DOCX file formats
"""

import os
import hashlib
from typing import List, Dict, Any, Optional, Iterator
from pathlib import Path

import fitz  # PyMuPDF
import lasio
import docx2txt


class BaseLoader:
    """Base class for document loaders"""

    def __init__(self, file_path: str):
        self.file_path = Path(file_path)
        self.filename = self.file_path.name

    def load(self) -> List[Dict[str, Any]]:
        """Load document and return list of chunks with metadata"""
        raise NotImplementedError

    def _compute_hash(self, content: str) -> str:
        """Compute MD5 hash of content"""
        return hashlib.md5(content.encode()).hexdigest()


class PDFLoader(BaseLoader):
    """Loader for PDF documents"""

    def load(self) -> List[Dict[str, Any]]:
        """Load PDF and extract text chunks with page metadata"""
        chunks = []

        try:
            doc = fitz.open(self.file_path)

            for page_num, page in enumerate(doc, start=1):
                text = page.get_text()

                if not text.strip():
                    continue

                # Detect if page has tables
                has_tables = self._detect_tables(text)

                # Clean text
                text = self._clean_text(text)

                chunks.append({
                    "content": text,
                    "metadata": {
                        "filename": self.filename,
                        "page": page_num,
                        "has_tables": has_tables,
                        "source": f"{self.filename} p.{page_num}"
                    }
                })

            doc.close()

        except Exception as e:
            raise RuntimeError(f"Error loading PDF {self.filename}: {str(e)}")

        return chunks

    def _detect_tables(self, text: str) -> bool:
        """Detect if page likely contains tables"""
        # Check for table-related keywords
        if "table" in text.lower():
            return True

        # Check for pipe character patterns (common in table representations)
        lines = text.split('\n')
        pipe_count = sum(1 for line in lines if '|' in line)
        if pipe_count > len(lines) * 0.3:
            return True

        return False

    def _clean_text(self, text: str) -> str:
        """Clean extracted text"""
        # Remove excessive whitespace
        lines = [line.strip() for line in text.split('\n')]
        lines = [line for line in lines if line]
        return '\n'.join(lines)


class LASLoader(BaseLoader):
    """Loader for LAS (Log ASCII Standard) files"""

    def load(self) -> List[Dict[str, Any]]:
        """Load LAS file and extract well header, curve stats, and depth summaries"""
        chunks = []

        try:
            las = lasio.read(self.file_path)

            # Extract well header information
            header_info = self._extract_header(las)
            chunks.append({
                "content": header_info,
                "metadata": {
                    "filename": self.filename,
                    "page": 0,
                    "has_tables": False,
                    "source": f"{self.filename} - Well Header"
                }
            })

            # Extract curve statistics
            curve_stats = self._extract_curve_statistics(las)
            if curve_stats:
                chunks.append({
                    "content": curve_stats,
                    "metadata": {
                        "filename": self.filename,
                        "page": 0,
                        "has_tables": True,
                        "source": f"{self.filename} - Curve Statistics"
                    }
                })

            # Extract depth-interval summaries every 100m
            depth_summaries = self._extract_depth_summaries(las)
            for i, summary in enumerate(depth_summaries):
                chunks.append({
                    "content": summary,
                    "metadata": {
                        "filename": self.filename,
                        "page": i + 1,
                        "has_tables": False,
                        "source": f"{self.filename} - Depth {i*100}-{(i+1)*100}m"
                    }
                })

        except Exception as e:
            raise RuntimeError(f"Error loading LAS {self.filename}: {str(e)}")

        return chunks

    def _extract_header(self, las: lasio.LASFile) -> str:
        """Extract well header information"""
        lines = ["WELL HEADER INFORMATION", "=" * 40]

        # Well name
        if las.well:
            well_name = las.well.get("WELL", las.well.get("WELL", "Unknown"))
            lines.append(f"Well: {well_name.value}")

        # Field
        if las.well and las.well.get("FIELD"):
            lines.append(f"Field: {las.well.FIELD.value}")

        # Location
        if las.well and las.well.get("LOC"):
            lines.append(f"Location: {las.well.LOC.value}")

        # Date
        if las.well and las.well.get("DATE"):
            lines.append(f"Date: {las.well.DATE.value}")

        # Service company
        if las.well and las.well.get("COMP"):
            lines.append(f"Company: {las.well.COMP.value}")

        # Run number
        if las.well and las.well.get("RUN"):
            lines.append(f"Run: {las.well.RUN.value}")

        # Coordinates
        if las.well:
            for coord in ["LAT", "LON", "EW", "NS", "X", "Y"]:
                if las.well.get(coord):
                    lines.append(f"{coord}: {getattr(las.well, coord).value}")

        # KB elevation
        if las.well and las.well.get("KB"):
            lines.append(f"KB Elevation: {las.well.KB.value} m")

        # Total depth
        if las.well and las.well.get("TDEP"):
            lines.append(f"Total Depth: {las.well.TDEP.value} m")

        return '\n'.join(lines)

    def _extract_curve_statistics(self, las: lasio.LASFile) -> str:
        """Extract curve mnemonic and statistics"""
        if not las.curves:
            return ""

        lines = ["CURVE STATISTICS", "=" * 40]
        lines.append(f"Total Curves: {len(las.curves)}")
        lines.append("")

        for curve in las.curves:
            if curve.mnemonic in ["DEPT", "DEPTH", "TIME"]:
                continue

            lines.append(f"Curve: {curve.mnemonic}")

            if curve.unit:
                lines.append(f"  Unit: {curve.unit}")

            if curve.descr:
                lines.append(f"  Description: {curve.descr}")

            # Get data for statistics
            try:
                data = las[curve.mnemonic]
                valid_data = [
                    x for x in data if x is not None and x != las.value_null]

                if valid_data:
                    lines.append(f"  Min: {min(valid_data):.4f}")
                    lines.append(f"  Max: {max(valid_data):.4f}")
                    lines.append(
                        f"  Mean: {sum(valid_data)/len(valid_data):.4f}")
                    lines.append(f"  Count: {len(valid_data)}/{len(data)}")
            except:
                pass

            lines.append("")

        return '\n'.join(lines)

    def _extract_depth_summaries(self, las: lasio.LASFile) -> List[str]:
        """Extract depth-interval summaries every 100m"""
        summaries = []

        try:
            # Find depth curve
            depth_curve = None
            for curve in las.curves:
                if curve.mnemonic in ["DEPT", "DEPTH"]:
                    depth_curve = curve.mnemonic
                    break

            if not depth_curve:
                return summaries

            depths = las[depth_curve]
            min_depth = min(d for d in depths if d is not None)
            max_depth = max(d for d in depths if d is not None)

            # Create 100m intervals
            interval_size = 100
            start_depth = int(min_depth // interval_size) * interval_size
            end_depth = int(max_depth // interval_size + 1) * interval_size

            for start in range(start_depth, end_depth, interval_size):
                end = start + interval_size

                # Find data in this interval
                mask = [(d >= start and d < end) for d in depths]

                if not any(mask):
                    continue

                lines = [f"DEPTH INTERVAL: {start}m - {end}m", "=" * 40]

                for curve in las.curves:
                    if curve.mnemonic in ["DEPT", "DEPTH", "TIME"]:
                        continue

                    try:
                        data = las[curve.mnemonic]
                        interval_data = [data[i]
                                         for i, m in enumerate(mask) if m]
                        valid_data = [
                            x for x in interval_data if x is not None and x != las.value_null]

                        if valid_data:
                            unit = curve.unit if curve.unit else ""
                            lines.append(f"{curve.mnemonic} ({unit}): "
                                         f"min={min(valid_data):.2f}, max={max(valid_data):.2f}, "
                                         f"avg={sum(valid_data)/len(valid_data):.2f}")
                    except:
                        continue

                summaries.append('\n'.join(lines))

        except Exception:
            pass

        return summaries


class DOCXLoader(BaseLoader):
    """Loader for DOCX documents"""

    def load(self) -> List[Dict[str, Any]]:
        """Load DOCX and extract text"""
        chunks = []

        try:
            text = docx2txt.process(self.file_path)

            if not text.strip():
                return chunks

            # Clean text
            text = self._clean_text(text)

            chunks.append({
                "content": text,
                "metadata": {
                    "filename": self.filename,
                    "page": 1,
                    "has_tables": "table" in text.lower(),
                    "source": self.filename
                }
            })

        except Exception as e:
            raise RuntimeError(f"Error loading DOCX {self.filename}: {str(e)}")

        return chunks

    def _clean_text(self, text: str) -> str:
        """Clean extracted text"""
        # Remove excessive whitespace
        lines = [line.strip() for line in text.split('\n')]
        lines = [line for line in lines if line]

        # Remove multiple empty lines
        cleaned = []
        prev_empty = False
        for line in lines:
            is_empty = len(line.strip()) == 0
            if is_empty and prev_empty:
                continue
            cleaned.append(line)
            prev_empty = is_empty

        return '\n'.join(cleaned)


def get_loader(file_path: str) -> BaseLoader:
    """
    Get appropriate loader based on file extension.

    Args:
        file_path: Path to the document

    Returns:
        Appropriate loader instance

    Raises:
        ValueError: If file type is not supported
    """
    ext = Path(file_path).suffix.lower()

    if ext == ".pdf":
        return PDFLoader(file_path)
    elif ext == ".las":
        return LASLoader(file_path)
    elif ext == ".docx":
        return DOCXLoader(file_path)
    else:
        raise ValueError(f"Unsupported file type: {ext}")
