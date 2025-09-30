import re
import os


def check_and_fix_m3u(file_path):
    """
    检查 M3U 文件格式是否符合标准，尝试修复常见问题，并统计频道数量。

    修复逻辑包括：
    1. 确保文件以 #EXTM3U 开头 (如果缺失则添加)。
    2. 清理孤立的媒体链接（没有紧跟在 #EXTINF 行后）。
    3. 清理孤立的 #EXTINF 行（没有紧跟媒体链接）。
    4. 移除格式不正确的 #EXTINF 行（缺少 duration）。

    :param file_path: M3U 文件的路径
    :return: (is_fixed, channel_count) - is_fixed 表示是否进行了修复，channel_count 是找到的有效频道数量
    """
    print(f"\n--- 正在处理文件：{file_path} ---")

    if not os.path.exists(file_path):
        print(f"错误：找不到文件 {file_path}")
        return (False, 0)

    try:
        # 1. 读取文件并移除空行
        with open(file_path, 'r', encoding='utf-8') as f:
            original_lines = [line.strip() for line in f.readlines()]
            lines = [line for line in original_lines if line]

        # 记录原始行数（包含空行）
        original_line_count = len(original_lines)

        if not lines:
            print("错误：文件内容为空。")
            return (False, 0)

        # 2. 检查并尝试修复
        fixed_lines = []
        channel_count = 0
        is_fixed = False

        # 检查和修复文件头
        if not lines[0].startswith("#EXTM3U"):
            print("警告：缺少 #EXTM3U 文件头。已添加。")
            fixed_lines.append("#EXTM3U")
            is_fixed = True

        i = 0
        while i < len(lines):
            line = lines[i]

            # 跳过已处理的文件头
            if line.startswith("#EXTM3U") and i == 0 and len(fixed_lines) > 0 and fixed_lines[0] == "#EXTM3U":
                i += 1
                continue
            elif line.startswith("#EXTM3U") and i == 0:
                fixed_lines.append(line)
                i += 1
                continue

            if line.startswith("#EXTINF"):
                # 检查 EXTINF 格式（必须包含 duration）
                # M3U 规范要求 duration 必须是数字（-1, 0, 或正整数）
                if not re.match(r'^#EXTINF:-?\d+', line):
                    print(
                        f"警告：原始行号 {original_lines.index(line.strip()) + 1} 的 #EXTINF 格式无效（缺少 duration 或属性）。已移除。")
                    is_fixed = True
                    i += 1
                    continue  # 移除此不合格的 EXTINF 行

                # 检查下一行是否是媒体链接
                if i + 1 < len(lines) and not lines[i + 1].startswith('#'):
                    # 格式正确：#EXTINF 后跟媒体链接
                    fixed_lines.append(line)
                    fixed_lines.append(lines[i + 1])
                    channel_count += 1
                    i += 2  # 跳过 EXTINF 和链接行
                else:
                    # 错误：#EXTINF 后缺少媒体链接
                    print(
                        f"警告：原始行号 {original_lines.index(line.strip()) + 1} 的 #EXTINF 后缺少媒体链接。已移除此行。")
                    is_fixed = True
                    i += 1  # 移除此孤立的 EXTINF 行

            elif not line.startswith("#"):
                # 错误：未标记的媒体链接（缺少 #EXTINF）
                print(f"警告：原始行号 {original_lines.index(line.strip()) + 1} 出现未标记的媒体链接。已移除。")
                is_fixed = True
                i += 1  # 移除此孤立的链接行

            elif line.startswith("#"):
                # 其他以 # 开头的行，如 #EXTVLCOPT, #EXTGRP 等，保留
                fixed_lines.append(line)
                i += 1

            else:
                i += 1  # 移动到下一行

        # 3. 结果总结和写回文件

        if is_fixed:
            # 写入修复后的文件
            print(f"\n--- 格式修复已完成 ---")
            print(f"原始文件行数：{original_line_count}")
            print(f"修复后有效行数：{len(fixed_lines)}")

            # 确保文件以换行符结尾，方便后续编辑
            final_content = '\n'.join(fixed_lines) + '\n'

            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(final_content)

            print(f"文件已修复并**覆盖保存**到 {file_path}")
        else:
            print("\n文件格式检查通过，无需修复。")

        print(f"\n统计结果：找到 **{channel_count}** 个有效电视频道。")
        return (is_fixed, channel_count)

    except Exception as e:
        print(f"处理文件时发生未预期错误: {str(e)}")
        return (False, 0)


# ======================================================
#                   使用示例
# ======================================================

# 指定您要处理的文件路径
file_to_check = 'new.m3u'

# 执行检查、修复和统计
is_fixed, count = check_and_fix_m3u(file_to_check)

print("\n--- 最终结果概览 ---")
print(f"文件路径: {file_to_check}")
print(f"是否进行了格式修复: {'是 (已保存)' if is_fixed else '否'}")
print(f"统计到的频道总数: {count}")