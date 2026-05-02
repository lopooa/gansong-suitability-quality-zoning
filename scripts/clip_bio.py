"""
此脚本为批量裁剪土壤地形数据、气象数据，需要分开设置输入输出路径。
需要裁剪的文件夹：
 - 土地地形变量
 - 气象数据（最大最小值月度温度、月度降水数据）
"""

import os
from pathlib import Path
import rasterio
from rasterio.mask import mask
from rasterio.crs import CRS
import fiona
from fiona.transform import transform_geom
import numpy as np

def clip_full_cover(input_raster, input_shapefile, output_raster):
    """
    批量裁剪保持原始 nodata 值，不修改数据，只裁出掩膜范围内的有效区域。
    """
    """
    正确裁剪全球BIO气候变量，按矢量范围（中国）裁剪，保留值，处理 nodata。
    """

    # === 打开栅格影像 ===
    with rasterio.open(input_raster) as src:
        raster_crs = src.crs or CRS.from_epsg(4326)  # 保底使用 EPSG:4326
        raster_data = src.read(1)  # 只读第一个波段
        raster_transform = src.transform
        raster_meta = src.meta.copy()

        # === 读取矢量并投影 ===
        with fiona.open(input_shapefile, "r") as shp:
            shp_crs = CRS.from_string(shp.crs_wkt or "EPSG:4326")
            shapes = [
                transform_geom(shp_crs.to_string(), raster_crs.to_string(), feat["geometry"])
                for feat in shp
            ]

        # === 裁剪：这里不要直接 nodata=-9999，否则 int8 会溢出 ===
        out_image, out_transform = mask(
            dataset=src,
            shapes=shapes,
            crop=True,
            filled=False
        )

        # === 转为 float32，并把掩膜区域填成 -9999 ===
        out_image = out_image.astype(np.float32).filled(-9999)

        # === 处理 NaN 和极端值 ===
        out_image[np.isnan(out_image)] = -9999
        out_image[out_image < -1e10] = -9999


        # === 更新元数据 ===
        raster_meta.update({
            "height": out_image.shape[1],
            "width": out_image.shape[2],
            "transform": out_transform,
            "crs": raster_crs,
            "nodata": -9999,
            "dtype": "float32"
        })

    # === 写出结果 ===
    os.makedirs(os.path.dirname(output_raster), exist_ok=True)
    with rasterio.open(output_raster, "w", **raster_meta) as dst:
        dst.write(out_image)

    print(f"✅ 裁剪成功：{output_raster}")

# ========================= 主程序 =========================
if __name__ == "__main__":

    base = Path(__file__).resolve().parent.parent
    data_root = base / "demo23"/ "data" / "wc2.1_cruts4.09_5m_tmin_2020-2024"
    shapefile = base / "demo23" / "data" / "国界" / "国家矢量.shp"
    output_root = base / "demo23" / "output" / "wc2.1_cruts4.09_5m_2020-2024_clip"
    output_root.mkdir(parents=True, exist_ok=True)

    # ===== 批量裁剪 bio*.tif 文件 =====
    for tif_file in sorted(data_root.glob("*.tif")):
        print(f"\n📦 正在裁剪: {tif_file.name}")
        out_path = output_root / tif_file.name
        clip_full_cover(str(tif_file), str(shapefile), str(out_path))
