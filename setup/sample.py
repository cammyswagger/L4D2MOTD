import json,urllib.request as u,time,sys
URL='http://127.0.0.1:8796/api/'
prompts={
 't2v':'低空航拍，清晨的阳光从右侧照亮深青色的海面。巨大的蓝绿色海浪迎面翻卷，破碎成洁白的浪花，金色水雾飞溅，镜头沿着浪尖向前滑行，远处是朦胧的高山。电影级自然纪录片，真实的水流和泡沫，逆光。',
 't2i':'自然纪录片的电影剧照，冬日蓝调时刻，远处深蓝色的雪松森林虚化成柔美的光斑。一只红狐狸站在雪地中，侧身回头望向镜头，琥珀色双眼，黑色的小鼻子，橘红色蓬松的毛发上落着点点细雪。夕阳在它的耳朵和毛发边缘勾勒出温暖的金色轮廓，飘落的雪花清晰可见。中近景，真实野生动物摄影，85毫米镜头，浅景深。'
}
for mode in sys.argv[1:]:
 while True:
  state=json.load(u.urlopen(URL+'state'))
  if state['image' if mode=='t2i' else 'video']:break
  time.sleep(2)
 body={'mode':mode,'style':'plain','aspect':'wide','level':'normal' if mode=='t2i' else 'draft','seed':2407 if mode=='t2i' else 1024,'seconds':2,'prompt':prompts[mode]}
 print(json.load(u.urlopen(u.Request(URL+'new',json.dumps(body).encode(),{'X-Studio-Key':state['key'],'Content-Type':'application/json'}))),flush=True)
