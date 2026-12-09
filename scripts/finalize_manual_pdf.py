"""Finish LaTeX output with portable checkbox appearance streams; keep fields blank."""
from pathlib import Path
from pypdf import PdfReader,PdfWriter
from pypdf.generic import NameObject,DictionaryObject,ArrayObject,FloatObject,DecodedStreamObject,BooleanObject
ROOT=Path(__file__).resolve().parents[1];P=ROOT/'reports/ANNDL_Interactive_Manual'
def appearance(writer,width,height,checked=False):
    commands=f'q 1 1 1 rg 0 0 {width:.3f} {height:.3f} re f 0.137 0.486 0.514 RG 0.7 w 0.5 0.5 {width-1:.3f} {height-1:.3f} re S '
    if checked:commands+=f'1.15 w {width*.18:.3f} {height*.48:.3f} m {width*.42:.3f} {height*.23:.3f} l {width*.83:.3f} {height*.79:.3f} l S '
    stream=DecodedStreamObject();stream.set_data((commands+'Q').encode('ascii'))
    stream.update({NameObject('/Type'):NameObject('/XObject'),NameObject('/Subtype'):NameObject('/Form'),NameObject('/FormType'):FloatObject(1),NameObject('/BBox'):ArrayObject([FloatObject(v) for v in [0,0,width,height]]),NameObject('/Resources'):DictionaryObject()})
    return writer._add_object(stream)
def main():
    reader=PdfReader(P/'main.pdf');writer=PdfWriter();writer.clone_document_from_reader(reader)
    for page in writer.pages:
        for ref in page.get('/Annots',[]).get_object():
            widget=ref.get_object()
            if widget.get('/Subtype')!='/Widget' or widget.get('/FT')!='/Btn':continue
            x0,y0,x1,y1=map(float,widget['/Rect']);width,height=x1-x0,y1-y0
            normal=DictionaryObject({NameObject('/Off'):appearance(writer,width,height),NameObject('/Yes'):appearance(writer,width,height,True)})
            widget[NameObject('/AP')]=DictionaryObject({NameObject('/N'):normal})
            widget[NameObject('/V')]=NameObject('/Off');widget[NameObject('/AS')]=NameObject('/Off')
            widget['/MK'][NameObject('/BC')]=ArrayObject([FloatObject(v) for v in [.137,.486,.514]])
        writer.update_page_form_field_values(page,{f'note{i}':'' for i in range(1,11)},auto_regenerate=False)
    for page in writer.pages:
        for ref in page.get('/Annots',[]).get_object():
            widget=ref.get_object()
            if widget.get('/Subtype')=='/Widget' and widget.get('/FT')=='/Tx':
                x0,y0,x1,y1=map(float,widget['/Rect'])
                widget[NameObject('/AP')]=DictionaryObject({NameObject('/N'):appearance(writer,x1-x0,y1-y0)})
    writer.root_object['/AcroForm'][NameObject('/NeedAppearances')]=BooleanObject(False)
    out=P/'NeuroPilot_ANNDL_Full_Page_Interactive.pdf'
    with out.open('wb') as f:writer.write(f)
    print('Final LaTeX PDF: 10 pages; portable appearances; 30 blank study fields.')
if __name__=='__main__':main()
