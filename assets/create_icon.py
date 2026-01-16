"""建立 App Icon - 簡化版"""
from PIL import Image, ImageDraw

def create_icon():
    sizes = [16, 32, 64, 128, 256, 512, 1024]
    
    for size in sizes:
        # 建立圖像
        img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        
        # 繪製圓形背景 - 藍色
        padding = size // 10
        draw.ellipse(
            [padding, padding, size - padding, size - padding],
            fill=(52, 152, 219, 255),
        )
        
        # 繪製內圈 - 白色
        inner_padding = size // 4
        draw.ellipse(
            [inner_padding, inner_padding, size - inner_padding, size - inner_padding],
            fill=(255, 255, 255, 255),
        )
        
        # 繪製中心點 - 綠色（代表運行狀態）
        center_padding = size // 3
        draw.ellipse(
            [center_padding, center_padding, size - center_padding, size - center_padding],
            fill=(46, 204, 113, 255),
        )
        
        # 儲存
        img.save(f'icon_{size}.png')
        print(f"Created icon_{size}.png")

if __name__ == "__main__":
    create_icon()
