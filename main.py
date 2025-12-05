import logging

from src.lmdiprocess import LmdiProcess
from config.config import Config

if __name__ == "__main__":
    config: Config = Config.from_json()
    config.setup_logger()
    
    logger = logging.getLogger(f"CCR_LMDI.{__name__}")
    
    while True:
        convert_need = input("请问是否需要将下载的excel文件转换为csv文件?\n"
                             "请输入'yes' or 'no'\n"
                             "如果输入no, 请确保项目中data文件夹存在符合要求的csv文件数据: ")
        if convert_need not in ["yes", 'no']:
            logger.warning("输入错误, 请输入'yes' or 'no' .")
            continue
        break
    
    if convert_need == 'yes':
        dir_path = input("请输入待转换的'文件夹'路径\n"
                         "注意: 是 文件夹 路径而非 文件 路径: ").strip().strip("'").strip('"')
    else:
        dir_path = None
        
    lmdiprocess: LmdiProcess = LmdiProcess(convert_need)
    lmdiprocess.run(dir_path=dir_path)