from PIL import Image, ImageFilter
import os

input_path = r'C:\Users\seokhyeon\Desktop\업무\logo.png'
output_path = r'C:\Users\seokhyeon\Desktop\업무\logo_v6.ico' # 🛑 캐시 회피용 v6

if not os.path.exists(input_path):
    print(f"❌ 원본 파일이 없습니다: {input_path}")
else:
    # 1. 원본 열기 및 투명도 유지
    img = Image.open(input_path).convert("RGBA")
    
    # 2. 여백 자동 절삭
    bbox = img.getbbox()
    if bbox: 
        img = img.crop(bbox)
        
    # 3. 1:1 정사각형 캔버스 생성
    width, height = img.size
    max_dim = max(width, height)
    base_img = Image.new("RGBA", (max_dim, max_dim), (255, 255, 255, 0))
    base_img.paste(img, ((max_dim - width) // 2, (max_dim - height) // 2))

    # 4. 🛑 계단식 축소 및 언샵 마스크(강제 선명화) 적용
    target_sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (24, 24), (16, 16)]
    icon_images = []
    
    current_img = base_img
    for size in target_sizes:
        # 고품질 필터로 리사이징
        resized = current_img.resize(size, Image.Resampling.LANCZOS)
        
        # 사이즈가 작아질 때(64 이하) 경계선 강제 선명화(Unsharp Mask) 폭격
        if size[0] <= 64:
            # 투명도(Alpha) 채널 잠시 분리 후 RGB에만 필터 적용 (투명도 깨짐 방지)
            r, g, b, a = resized.split()
            rgb = Image.merge("RGB", (r, g, b))
            # radius, percent, threshold 조정으로 칼같은 선명도 확보
            rgb = rgb.filter(ImageFilter.UnsharpMask(radius=2, percent=200, threshold=3))
            r, g, b = rgb.split()
            resized = Image.merge("RGBA", (r, g, b, a))
            
        icon_images.append(resized)

    # 5. 아이콘 패키징 저장
    icon_images[0].save(
        output_path, 
        format='ICO', 
        sizes=target_sizes,
        append_images=icon_images[1:]
    )
    
    print(f"🚀 망분리 환경 돌파 완료! 극한 선명도 아이콘 생성: {output_path}")