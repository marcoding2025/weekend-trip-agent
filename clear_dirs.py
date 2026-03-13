import os
import shutil
import sys

# 需要清空的目录列表
DIRS_TO_CLEAR = [
    'results/plans',  # 优先清空plans目录
    'prompts_log',
    'cache/tool_results/other_tools',
    'cache/tool_results/xhs_search',
    'cache/planning_docs',
    # 'MediaCrawler/browser_data/xhs_user_data_dir',
    'MediaCrawler/data/xhs/json',
]

# 清空目录内容但保留目录本身
def clear_dir_content(dir_path):
    if not os.path.exists(dir_path):
        print(f"目录不存在，跳过: {dir_path}")
        return
    for filename in os.listdir(dir_path):
        file_path = os.path.join(dir_path, filename)
        try:
            if os.path.isfile(file_path) or os.path.islink(file_path):
                os.remove(file_path)
            elif os.path.isdir(file_path):
                shutil.rmtree(file_path)
        except Exception as e:
            print(f"无法删除 {file_path}: {e}")

# 清空cache下所有session_开头的子文件夹内容
def clear_cache_sessions(cache_dir='cache'):
    if not os.path.exists(cache_dir):
        print(f"cache目录不存在，跳过: {cache_dir}")
        return
    for name in os.listdir(cache_dir):
        session_path = os.path.join(cache_dir, name)
        if os.path.isdir(session_path) and name.startswith('session_'):
            clear_dir_content(session_path)

if __name__ == '__main__':
    # 检查命令行参数
    if len(sys.argv) > 1:
        arg = sys.argv[1].strip().lower()
        if arg == 'plans':
            print("仅清空: results/plans")
            clear_dir_content('results/plans')
            print("清理完成！")
            sys.exit(0)
    print("开始清空指定目录内容...")
    for dir_path in DIRS_TO_CLEAR:
        print(f"清空: {dir_path}")
        clear_dir_content(dir_path)
    print("清空cache/session_*")
    clear_cache_sessions('cache')
    print("清理完成！") 