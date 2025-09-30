import re
import os
import logging
from typing import Optional, Dict, Tuple, List

# 配置日志（与上一个优化版本一致，方便控制输出）
logger = logging.getLogger(__name__)
# 默认设置为 INFO 级别，只输出关键信息
logger.setLevel(logging.INFO)
if not logger.handlers:
    ch = logging.StreamHandler()
    formatter = logging.Formatter('%(message)s')
    ch.setFormatter(formatter)
    logger.addHandler(ch)


def get_channel_name_and_line(extinf_line: str, is_update_file: bool = False) -> Optional[Tuple[str, str]]:
    """
    辅助函数：从 #EXTINF 行中提取频道名称。

    Args:
        extinf_line: #EXTINF 行的内容。
        is_update_file: True 允许从逗号后提取名称 (更灵活的模式)。

    Returns:
        (channel_name_key, original_name) 或 None。
    """
    # 尝试1: 优先从 tvg-name 属性提取
    match_tvg_name = re.search(r'tvg-name="([^"]+)"', extinf_line)
    if match_tvg_name:
        original_name = match_tvg_name.group(1).strip()
        return original_name.lower(), original_name

    # 仅在处理更新文件时，允许从最后一个逗号后面提取 (灵活模式)
    if is_update_file:
        # 尝试2: 如果没有 tvg-name 属性，则从最后一个逗号后面提取
        match_comma_name = re.search(r',([^,\n]+)$', extinf_line)
        if match_comma_name:
            original_name = match_comma_name.group(1).strip()
            return original_name.lower(), original_name

    return None


def merge_m3u_files_strict(base_m3u_file_path: str, update_m3u_file_path: str, output_m3u_file_path: str,
                           debug_mode: bool = False):
    """
    根据 tvg-name 严格匹配并替换 URL，只保留匹配成功的频道。
    """
    if debug_mode:
        logger.setLevel(logging.DEBUG)
    else:
        logger.setLevel(logging.INFO)

    logger.info(f"--- 脚本启动 (严格匹配模式) ---")
    logger.info(f"  基础文件: '{base_m3u_file_path}'")
    logger.info(f"  更新文件: '{update_m3u_file_path}'")
    logger.info(f"  输出文件: '{output_m3u_file_path}'")
    if debug_mode:
        logger.info(f"  调试模式已开启。")

    try:
        # 1. 检查文件存在性
        if not os.path.exists(base_m3u_file_path):
            raise FileNotFoundError(f"错误: 基础M3U文件不存在: '{base_m3u_file_path}'")
        if not os.path.exists(update_m3u_file_path):
            raise FileNotFoundError(f"错误: 更新M3U文件不存在: '{update_m3u_file_path}'")

        # --- 2. 从更新文件提取频道名（小写键）到 URL 的映射 ---
        update_data: Dict[str, str] = {}
        logger.debug(f"\n--- 1. 解析更新文件 '{update_m3u_file_path}' ---")

        with open(update_m3u_file_path, 'r', encoding='utf-8') as f_update:
            lines = [line.strip() for line in f_update.readlines() if line.strip()]

        current_extinf_line = None
        for line in lines:
            if line.startswith("#EXTINF"):
                current_extinf_line = line
            elif (line.startswith("http://") or line.startswith("https://")) and current_extinf_line:
                # 尝试从 EXTINF 行提取频道名
                name_info = get_channel_name_and_line(current_extinf_line, is_update_file=True)

                if name_info:
                    key, original_name = name_info
                    update_data[key] = line  # URL
                    logger.debug(f"  - 提取更新: '{original_name}' (键: '{key}')")
                else:
                    logger.debug(f"  - 警告: EXTINF '{current_extinf_line}' 未提取到频道名，跳过其URL。")

                current_extinf_line = None  # 清除状态，等待下一个 EXTINF

        logger.info(f"\n[INFO] 更新文件中提取到 {len(update_data)} 个有效频道链接。")
        logger.debug(f"--- 完成解析更新文件 ---")

        # --- 3. 读取基础文件，匹配并生成合并后的内容 ---
        merged_lines: List[str] = ["#EXTM3U\n"]
        match_count = 0
        logger.debug(f"\n--- 2. 匹配基础文件 '{base_m3u_file_path}' ---")

        with open(base_m3u_file_path, 'r', encoding='utf-8') as f_base:
            for raw_line in f_base:
                stripped_line = raw_line.strip()

                if stripped_line.startswith("#EXTINF"):
                    # 基础文件只要求从 tvg-name 属性提取
                    name_info = get_channel_name_and_line(stripped_line, is_update_file=False)

                    if name_info:
                        key, original_name = name_info

                        # 核心匹配逻辑：只有在更新数据中找到了，才添加到输出列表
                        if key in update_data:
                            new_url = update_data[key]
                            merged_lines.append(raw_line)  # 保留基础文件中的 #EXTINF 行
                            merged_lines.append(new_url + '\n')  # 添加更新后的 URL + 换行
                            match_count += 1
                            logger.debug(f"  - 成功匹配: '{original_name}' (键: '{key}')")
                        else:
                            # 基础文件中的频道未匹配到，直接忽略 (即移除)
                            logger.debug(f"  - 未匹配到: '{original_name}'，已移除。")
                    else:
                        logger.debug(f"  - 基础文件 EXTINF 未含 tvg-name，已移除: '{stripped_line}'")

                # 忽略基础文件中的 EXTM3U 和 URL 行（因为URL会被更新URL替换，且未匹配到的频道不需要其旧URL）
                elif stripped_line.startswith("#EXTM3U"):
                    # 避免在输出中重复添加 #EXTM3U
                    pass
                elif stripped_line:
                    logger.debug(f"  - 忽略基础文件中非 #EXTINF 行: '{stripped_line}'")

        logger.debug(f"--- 完成匹配基础文件 ---")

        # --- 4. 写入最终输出文件 ---
        logger.info(f"\n[INFO] 开始写入输出文件 '{output_m3u_file_path}'...")
        with open(output_m3u_file_path, 'w', encoding='utf-8') as f_output:
            f_output.writelines(merged_lines)

        logger.info(f"✅ 文件合并完成。共匹配并输出了 {match_count} 个频道。")

    except FileNotFoundError as e:
        logger.error(f"❌ 错误: 文件不存在 - {e}")
    except Exception as e:
        logger.error(f"❌ 处理文件时发生意外错误: {str(e)}", exc_info=True)
    finally:
        logger.info("--- 脚本结束 ---")


# --- 示例配置 ---
BASE_M3U_FILENAME = '51_zmt.m3u'
UPDATE_M3U_FILENAME = 'update1.m3u'
OUTPUT_M3U_FILENAME = 'update.m3u'

# 调用合并函数
# debug_mode=True 会输出详细的匹配和移除过程
merge_m3u_files_strict(
    base_m3u_file_path=BASE_M3U_FILENAME,
    update_m3u_file_path=UPDATE_M3U_FILENAME,
    output_m3u_file_path=OUTPUT_M3U_FILENAME,
    debug_mode=True
)