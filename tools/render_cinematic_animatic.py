#!/usr/bin/env python3
"""CPU-only illustrated animatic renderer for শেষ প্রদর্শনী.
Creates one motion-storyboard MP4 per scene plus a combined preview.
This does not generate photoreal AI footage.
"""
from __future__ import annotations
import argparse, json, os, shutil, subprocess, zipfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1280, 720, 24
SCENES = [
("শেষ প্রদর্শনী","প্রভা টকিজ | রাত","এক অচেনা হাত পোড়া ফিল্মের টুকরো লুকিয়ে রাখে।","cinema"),
("কালীনগরে ফেরা","লোকাল ট্রেন | সকাল","ইশানী বহু বছর পর ভেজা শহরে ফিরে আসে।","train"),
("পুরোনো মুখ","প্রভা টকিজ | সকাল","ভাঙার নোটিশের সামনে ইশানী ও অর্কর পুনর্মিলন।","cinema"),
("ফাঁকা হল","প্রভা টকিজ | সকাল","ধুলো, ছেঁড়া পোস্টার, লাল আসন ও পুরোনো প্রজেক্টর।","cinema"),
("শেষ রিলের খাম","সেন বাড়ি | দুপুর","গোপালের নোট: ছবির চেয়ে শব্দটা মন দিয়ে শুনবে।","house"),
("শব্দের ভিতরে","রাজুর দোকান | বিকেল","পোড়া রিলের শব্দে চেন ও বন্ধ দরজার আওয়াজ।","studio"),
("গোপালের মৃত্যু","হলের পেছন দিক | সন্ধ্যা","পুলিশ আসে; ফারিদা ঘটনাস্থল ঘিরে ফেলেন।","police"),
("পুরোনো রিপোর্ট","থানা | রাত","অনিমেষ সেনের পুরোনো অগ্নিকাণ্ডের ফাইল খোলা হয়।","police"),
("বারো মিনিট","রেকর্ড রুম | রাত","সরকারি রিপোর্ট ও বিদ্যুৎ লগে সময়ের অসঙ্গতি।","archive"),
("তিনবার ঘণ্টা","নদীঘাট | রাত","ঘণ্টার অনুরণন রিলের শব্দের সঙ্গে মিলে যায়।","river"),
("শীলার নীরবতা","স্কুল | সকাল","শীলা চাবির কথা এড়িয়ে যায়।","school"),
("জমির প্রস্তাব","প্রভা টকিজ | দুপুর","মৃণাল জমি কেনার প্রস্তাব দেয়; ইশানী সই করে না।","office"),
("প্রতিফলনের মানুষ","রাজুর দোকান | বিকেল","পোড়া ফ্রেমে নিরাপত্তা-জ্যাকেটের প্রতিফলন।","studio"),
("গোপালের নোটবুক","গোপালের ঘর | সন্ধ্যা","পুরোনো টিকিট ও পলাশের নামের সূত্র।","house"),
("বাবার কণ্ঠ","সেন বাড়ি | রাত","ক্যাসেটে অনিমেষের কণ্ঠ: দরজাটা খোলা রেখো।","house"),
("অর্ধসত্যের খবর","সংবাদঘর | সকাল","অর্কর প্রতিবেদন নিয়ে সম্পাদকের চাপ।","office"),
("স্মৃতিফলক","কালীনগর | বিকেল","সুশান্ত শহরের শান্তির কথা বলে; ইশানী প্রশ্ন তোলে।","memorial"),
("শৈশবের আলো","প্রভা টকিজ | অতীত","ছোট ইশানীকে ফিল্মের ছিদ্র বোঝায় অনিমেষ।","cinema"),
("মৃত্যুর সময়","ফারিদার অফিস | রাত","গোপালের ঘরের তালা ও থেমে যাওয়া ঘড়ির রিপোর্ট।","police"),
("প্রথম প্রদর্শনী","প্রভা টকিজ | রাত","রিলে শোনা যায়—পেছনের দরজাটা বাইরে থেকে আটকানো।","screen"),
("হারানো নাম","স্কুল আর্কাইভ | সকাল","পুরোনো ছবিতে কিশোর পলাশকে শনাক্ত করা হয়।","archive"),
("ছাদের পথ","প্রভা টকিজ | দুপুর","ইশানী ও অর্ক আগুনের রাতের পালানোর পথ খোঁজে।","cinema"),
("পোস্টকার্ড","মিতালির বাড়ি | বিকেল","পলাশের বোন একটি পুরোনো পোস্টকার্ড দেয়।","house"),
("জোড়া রেকর্ডিং","রাজুর দোকান | রাত","সাউন্ডট্র্যাকে পরে জোড়া দেওয়া অংশ শনাক্ত হয়।","studio"),
("বদলানো পাতা","ফায়ার সার্ভিস অফিস | সকাল","পুরোনো নথিতে সুশান্তের সই পাওয়া যায়।","archive"),
("মৃণালের গুদাম","গুদাম | দুপুর","অবৈধ বৈদ্যুতিক সরঞ্জামের হিসাব নিয়ে সংঘাত।","warehouse"),
("ঘণ্টাঘর","নদীঘাট | সন্ধ্যা","বৃদ্ধ ঘণ্টারক্ষক আগুনের রাতের কথা মনে করেন।","river"),
("ডার্করুম","অর্কর ঘর | রাত","প্রতিফলনের ছবিতে সুশান্তের ঘড়ির মিল।","darkroom"),
("ভাঙা তালা","প্রভা টকিজ | গভীর রাত","কেউ প্রজেকশন ঘর তছনছ করে সতর্কবার্তা রেখেছে।","cinema"),
("শান্তির মুখোশ","দাতব্য সংস্থা | সকাল","সুশান্ত ইশানীকে থামাতে চায়; কথায় ফাঁক ধরা পড়ে।","office"),
("শহরের বাইরে","বাস | বিকেল","ইশানী ও অর্ক নিজেদের নীরবতার দায় স্বীকার করে।","train"),
("ভ্রাম্যমাণ সিনেমা","স্কুলের মাঠ | সন্ধ্যা","পলাশ প্রজেক্টর চালায়; বহু বছর পর তার মুখ দেখা যায়।","screen"),
("পলাশের সাক্ষ্য","তাঁবুর বাইরে | রাত","পলাশ বলে, অনিমেষ তাকে ছাদপথে বাঁচিয়েছিলেন।","house"),
("নেগেটিভের বাক্স","পলাশের ঘর | রাত","পুরোনো নেগেটিভে দরজার তালার সূত্র।","house"),
("ফেরার পথ","কালীনগর | ভোর","প্রমাণের কপি তৈরি হয়; সাক্ষীদের নিরাপত্তা নিশ্চিত হয়।","train"),
("চাবির স্বীকারোক্তি","শীলার বাড়ি | সকাল","শীলা ভয়ে চাবি সরিয়ে রাখার কথা স্বীকার করে।","house"),
("প্রমাণের টেবিল","থানা | দুপুর","ফারিদা অডিও, নথি ও সাক্ষ্য মিলিয়ে দেখেন।","police"),
("জিজ্ঞাসাবাদ","থানা | সন্ধ্যা","সুশান্ত প্রথমে অস্বীকার করে; নথির মুখে কথা বদলায়।","police"),
("শেষ শো","প্রভা টকিজ | রাত","শহরের সামনে উদ্ধার করা রিল চলে; পলাশ নিজের নাম বলে।","screen"),
("নতুন আলো","প্রভা টকিজ | ভোর","হল আর্কাইভে রূপান্তরের সিদ্ধান্ত; প্রজেক্টর জ্বলে ওঠে।","cinema"),
]
PALETTE = {
"cinema":((8,14,28),(57,27,38),(246,181,112)),
"train":((14,35,49),(51,77,80),(223,182,128)),
"house":((28,27,27),(89,65,48),(218,171,112)),
"studio":((12,29,38),(39,63,69),(95,210,198)),
"police":((9,20,30),(43,51,57),(229,123,92)),
"archive":((27,29,34),(77,66,52),(219,183,125)),
"river":((5,21,34),(19,48,60),(225,170,99)),
"school":((34,55,58),(96,103,79),(232,194,133)),
"office":((22,31,38),(68,61,48),(226,180,109)),
"memorial":((31,43,49),(81,87,75),(220,176,112)),
"screen":((8,17,28),(37,30,42),(246,194,121)),
"warehouse":((19,27,32),(65,56,45),(221,153,88)),
"darkroom":((5,17,26),(24,42,51),(235,111,84)),
}
def font_for(size):
    path="/usr/share/fonts/truetype/noto/NotoSansBengali-Regular.ttf"
    if os.path.exists(path): return ImageFont.truetype(path,size)
    return ImageFont.load_default()
def make_still(path: Path, i: int, scene):
    title, setting, desc, kind = scene
    top,bottom,glow=PALETTE[kind]
    im=Image.new("RGBA",(W,H),(0,0,0,255)); d=ImageDraw.Draw(im,"RGBA")
    for y in range(H):
        t=y/(H-1); c=tuple(int(top[k]*(1-t)+bottom[k]*t) for k in range(3))
        d.line((0,y,W,y),fill=c)
    horizon=455
    for j in range(12):
        x=j*120-20; bh=85+((j*43+i*17)%150)
        d.rectangle((x,horizon-bh,x+86,horizon+35),fill=(5,10,16,178))
        for wy in range(horizon-bh+20,horizon-8,29):
            for wx in range(x+13,x+78,22):
                if (wx+wy+i)%3: d.rectangle((wx,wy,wx+6,wy+10),fill=(*glow,70))
    d.rectangle((0,horizon+20,W,H),fill=(4,9,15,100))
    if kind=="cinema" or kind=="screen":
        d.polygon([(300,480),(420,320),(865,320),(990,480)],fill=(15,17,22,245),outline=(190,142,88,210))
        d.rectangle((360,440,920,660),fill=(34,26,29,245),outline=(191,137,83,220),width=3)
        d.rectangle((485,345,795,416),fill=(62,28,34,245),outline=(217,164,103,220),width=3)
        d.rectangle((520,360,760,401),fill=(11,17,24,255))
        for x in range(535,755,24): d.ellipse((x,351,x+6,358),fill=(255,201,118,230))
        d.rectangle((540,500,740,640),fill=(4,10,16,255),outline=(192,145,91,220),width=3)
        if kind=="screen": d.polygon([(650,205),(615,460),(890,520)],fill=(255,228,176,33))
    elif kind=="train":
        d.rounded_rectangle((90,300,1180,530),radius=30,fill=(11,23,31,245),outline=(189,150,101,210),width=4)
        for x in range(140,1080,175):
            d.rounded_rectangle((x,330,x+130,430),radius=7,fill=(7,18,26,255),outline=(180,144,103,210),width=3)
        for x in (245,520,795): d.ellipse((x,495,x+85,580),fill=(3,7,11,255),outline=(165,131,96,190),width=5)
    elif kind=="river":
        d.rectangle((0,485,W,H),fill=(3,21,34,225))
        for y in range(515,700,25): d.line((100,y,1180,y+8),fill=(*glow,45),width=2)
        d.rectangle((890,255,1005,500),fill=(24,30,34,240),outline=(166,133,94,170),width=3)
        d.polygon([(870,255),(948,180),(1024,255)],fill=(24,30,34,240))
        d.ellipse((925,292,966,334),outline=(*glow,220),width=5)
    elif kind=="police":
        d.rectangle((250,175,1030,540),fill=(25,33,40,245),outline=(162,132,98,170),width=3)
        for x in (330,510,690,870): d.rectangle((x,220,x+80,322),fill=(6,15,22,250),outline=(130,115,95,170),width=2)
        d.rectangle((440,355,840,540),fill=(9,17,23,250))
    else:
        d.rectangle((150,330,1130,570),fill=(12,19,24,195),outline=(166,132,93,95),width=2)
        for x in range(190,1100,160):
            d.rectangle((x,360,x+95,445),fill=(9,19,26,230),outline=(*glow,105),width=2)
    # Foreground person silhouette and practical light bloom.
    cx=370+(i*79)%520
    d.ellipse((cx-27,345,cx+27,400),fill=(3,7,12,255))
    d.polygon([(cx-52,402),(cx+52,402),(cx+92,670),(cx-92,670)],fill=(4,8,13,250))
    bloom=Image.new("RGBA",(W,H),(0,0,0,0)); bd=ImageDraw.Draw(bloom)
    hx=940 if i%2==0 else 260; hy=245+(i%3)*35
    bd.ellipse((hx-110,hy-110,hx+110,hy+110),fill=(*glow,50))
    im.alpha_composite(bloom.filter(ImageFilter.GaussianBlur(48)))
    d=ImageDraw.Draw(im,"RGBA")
    if kind in ("cinema","train","river","screen","house"):
        for n in range(100):
            x=(n*97+i*41)%W; y=(n*53+i*79)%H
            d.line((x,y,x-9,y+31),fill=(166,202,216,32+(n%4)*8),width=1)
    d.rectangle((26,24,W-26,H-24),outline=(235,205,164,75),width=2)
    d.rounded_rectangle((58,52,370,101),radius=11,fill=(2,7,13,185),outline=(230,190,132,115),width=1)
    d.text((78,76),f"SURNOVA  |  SCENE {i+1:02d}",font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",18),fill=(238,203,156,245),anchor="lm")
    d.rounded_rectangle((58,535,960,665),radius=13,fill=(2,7,12,190),outline=(226,186,128,110),width=2)
    d.text((88,558),title,font=font_for(45),fill=(255,240,216,255),stroke_width=1,stroke_fill=(12,10,9,220))
    d.text((92,619),setting,font=font_for(25),fill=(235,194,139,255))
    im.convert("RGB").save(path,quality=93)
def run(args): subprocess.run(args,check=True)
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--output",default="release/animatic")
    ap.add_argument("--seconds-per-scene",type=int,default=8)
    ap.add_argument("--limit",type=int,default=40)
    args=ap.parse_args()
    if not shutil.which("ffmpeg"): raise SystemExit("ffmpeg is required")
    out=Path(args.output); clips=out/"clips"; clips.mkdir(parents=True,exist_ok=True)
    lines=[]; selected=SCENES[:max(1,min(args.limit,len(SCENES)))]
    for i,scene in enumerate(selected):
        still=out/f"scene_{i+1:02d}.jpg"; make_still(still,i,scene)
        clip=clips/f"{i+1:03d}.mp4"
        zoom="min(zoom+0.00045,1.055)" if i%2==0 else "max(1.055-on/180,1.0)"
        vf=(f"scale=1360:765:force_original_aspect_ratio=increase,crop=1360:765,"
            f"zoompan=z='{zoom}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"d=1:s=1280x720:fps={FPS},fps={FPS},format=yuv420p")
        run(["ffmpeg","-y","-hide_banner","-loglevel","error","-loop","1","-framerate",str(FPS),"-i",str(still),
             "-t",str(args.seconds_per_scene),"-vf",vf,"-an","-c:v","libx264","-preset","ultrafast","-crf","25",
             "-pix_fmt","yuv420p","-movflags","+faststart",str(clip)])
        lines.append(f"file '{clip.resolve()}'")
        print(f"Rendered scene {i+1}/{len(selected)}",flush=True)
    (out/"concat.txt").write_text("\n".join(lines)+"\n",encoding="utf-8")
    preview=out/"Last_Screening_Illustrated_Animatic.mp4"
    run(["ffmpeg","-y","-hide_banner","-loglevel","error","-f","concat","-safe","0","-i",str(out/"concat.txt"),
         "-c","copy","-movflags","+faststart",str(preview)])
    manifest={"project":"শেষ প্রদর্শনী","type":"illustrated cinematic animatic / motion storyboard",
              "not_photorealistic_ai_footage":True,"scene_count":len(selected),
              "seconds_per_scene":args.seconds_per_scene,"runtime_seconds":len(selected)*args.seconds_per_scene,
              "fps":FPS,"resolution":"1280x720",
              "scenes":[{"scene":i+1,"title":s[0],"setting":s[1],"description":s[2]} for i,s in enumerate(selected)]}
    (out/"animatic_manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    with zipfile.ZipFile(out/"Last_Screening_Individual_Scene_Clips.zip","w",zipfile.ZIP_DEFLATED) as z:
        for clip in sorted(clips.glob("*.mp4")): z.write(clip,arcname=f"clips/{clip.name}")
        z.write(out/"animatic_manifest.json",arcname="animatic_manifest.json")
    print(f"Created {preview} ({len(selected)*args.seconds_per_scene}s)")
if __name__=="__main__": main()
