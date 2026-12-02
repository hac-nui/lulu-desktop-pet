from build_art import *
k='rest-look';item=spec['clips'][k];sheet=Image.open(C/item['file']).convert('RGBA')
save(k,[idle_detail(sheet.crop((i%8*192,i//8*208,(i%8+1)*192,(i//8+1)*208))) for i in range(item['frames'])])
# Independent fallback uses nearest original 24 Hz exposure from the same take.
k='drink-sip';item=spec['clips'][k];src=Image.open(C/item['file']);dest=Image.new('RGBA',src.size)
for i in range(90):
    j=min(89,round(round(i*24/30)*30/24))
    dest.paste(src.crop((j%8*192,j//8*208,(j%8+1)*192,(j//8+1)*208)),(i%8*192,i//8*208))
fallback='drink-sip-motion22-fallback.webp';dest.save(C/fallback,lossless=True,exact=True,method=1)
current=json.loads(manifest.read_bytes());current['clips'][k]['fallback_file']=fallback;manifest.write_text(json.dumps(current,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
