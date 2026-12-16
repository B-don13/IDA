"""Generate original, small, deterministic test resources; not needed to run server."""
from pathlib import Path
import subprocess
from reportlab.pdfgen import canvas
from docx import Document
base=Path(__file__).resolve().parent/'assets'; (base/'hls').mkdir(parents=True,exist_ok=True)
for n,subject in [(1,'SELECT statement'),(2,'WHERE clause')]:
    p=canvas.Canvas(str(base/f'notes-{n}.pdf'),pagesize=(612,792)); p.setTitle(f'IDA Fixture - {subject}'); p.setFont('Helvetica-Bold',20); p.drawString(54,720,subject); p.setFont('Helvetica',12); p.drawString(54,680,f'Original synthetic lesson {n}. No third-party material.'); p.drawString(54,655,'SELECT name FROM students;'); p.save()
d=Document(); d.add_heading('Fixture practice exercise',0); d.add_paragraph('Write a query selecting a student name. This is original synthetic material.'); d.save(base/'practice.docx')
(base/'caption.vtt').write_text('WEBVTT\n\n00:00:00.000 --> 00:00:02.000\nIDA synthetic lesson media.\n\n00:00:02.000 --> 00:00:04.000\nEnd of sample.\n',encoding='utf-8')
(base/'diagram.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" width="340" height="90" viewBox="0 0 340 90"><rect width="340" height="90" rx="10" fill="#dbeafe"/><text x="170" y="50" text-anchor="middle" font-family="sans-serif" font-size="18" fill="#1e40af">SELECT → Result</text></svg>',encoding='utf-8')
subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i','testsrc2=size=320x180:rate=24','-f','lavfi','-i','sine=frequency=440:sample_rate=44100','-t','4','-c:v','libx264','-pix_fmt','yuv420p','-g','48','-c:a','aac','-movflags','+faststart',str(base/'lesson.mp4')],check=True)
subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-i',str(base/'lesson.mp4'),'-c','copy','-hls_time','2','-hls_list_size','0','-hls_segment_filename',str(base/'hls'/'part%02d.ts'),str(base/'hls'/'index.m3u8')],check=True)
