import pandas as pd
import logging

from pathlib import Path
from config.config import Config

# logging.basicConfig(
#     level = logging.INFO,
#     format="[%(levelname)s][%(asctime)s] %(message)s",
#     datefmt="%H:%M:%S"
# )


class ExcelToCsv():
    """ 该类将目标excel文件转换为csv文件
    该类接收目标excel文件的路径,
    读取文件后, 转换并输出csv文件至data文件夹
    """
    
    config: Config = Config.from_json()
    logger = logging.getLogger(f"CCR_LMDI.{__name__}")
    
    def __init__(self, path: str, number: int):
        """初始化 ExcelToCsv 类"""
        
        self.inout_path: str = path
        self.output_path: any = None
        self.number = number
        
    
    def path_exists(self, path: str) -> Path:
        """该方法校验传入的文件路径是否符合规范/是否存在
        
        Args:
            path: 目标文件路径
        
        Returns:
            目标文件路径Path实例
        """
        
        try:
            dir_path: Path = Path(path)
        except (ValueError, TypeError) as e:
            raise e("文件输入和输出的路径不符合规范, 请重新输入")
        
        dir_path.mkdir(parents=True, exist_ok=True)
        
        if dir_path.is_dir():
            return dir_path
        else:
            dir_path.unlink(missing_ok=True)
            raise ValueError("输入的路径不是包含数据的文件夹路径, 请重新输入")
        
    
    def read_single_file(self, path: Path) -> pd.DataFrame:
        """该方法读取单个文件数据

        Args:
            path (Path): 单个文件的路径

        Returns:
            pd.DataFrame: 读取到的单个文件数据
        """
        
        df_single = pd.read_excel(str(path.resolve()))
        
        df_single['T-1日期'] = pd.to_datetime(df_single['T-1日期'], format='mixed')
         
        return df_single
    
    
    def export_to_csv(self, df_single: pd.DataFrame) -> Path:
        """该方法将读取到的df数据输出为csv文件

        Args:
            df_single (pd.DataFrame): 读取到的数据

        Returns:
            Path: 文件输出的路径
        """
        
        day = df_single['T-1日期'].iloc[0].strftime("%m-%d")
        if self.number == 1:
            file_path = self.output_path / f"进线汇总-CCR-{day}.csv"
        elif self.number == 2:
            file_path = self.output_path / f"进线明细-CCR-{day}.csv"
        
        df_single.to_csv(str(file_path.resolve()))
        
        return file_path
    
    
    def get_file_path(self, path: Path) -> list[Path]:
        """读取文件夹, 获得需要的文件路径

        Args:
            path (Path): 文件夹路径

        Returns:
            list[Path]: 读取文件路径列表
        """
        
        file_list: list[Path] = list()
        if self.number == 1:
            pattern = "CCR*进线汇总*.xlsx"
        elif self.number == 2:
            pattern = "CCR*进线明细*.xlsx"
            
        for file_path in path.rglob(pattern):
            file_list.append(file_path)
        
        self.logger.info(f"一共读取到: {len(file_list)}个文件路径.")
        
        return file_list
            
    
    def run(self) -> list[Path]:
        """该类的主运行方法

        Returns:
            list[Path]: 清洗输出后的数据文件路径
        """
        self.logger.info("="*50)
        self.logger.info("Excel文件转换-开始")
        self.logger.info("="*50)
        
        if self.number == 1:
            self.logger.info("当前执行的是 '进行汇总'数据 流程")
            self.output_path = self.config.output_path["data_path"]
        elif self.number == 2:
            self.logger.info("当前执行的是 '进行明细'数据 流程")
            self.output_path = self.config.output_path["detail_path"]
        else:
            self.logger.error("传入ExcelToCsv类的number参数非0或1, 请检查代码")
            raise
        
        dir_path = self.path_exists(self.inout_path)
        self.output_path = self.path_exists(self.output_path)
        
        file_list = self.get_file_path(dir_path)
        data_list: list[Path] = list()
        
        count = 1
        for file_path in file_list:
            
            self.logger.info(f"第{count}/{len(file_list)}个文件正在转换")
            
            df_single = self.read_single_file(file_path)
            data_path = self.export_to_csv(df_single)
            data_list.append(data_path)
            count += 1
            
        self.logger.info(f"成功转换{len(data_list)}个文件")
        
        self.logger.info("="*50)
        self.logger.info("Excel文件转换成功-结束")
        self.logger.info("="*50)
        
        return data_list