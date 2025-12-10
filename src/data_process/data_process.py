import pandas as pd
import logging
import warnings

from pathlib import Path
from datetime import date
from config.config import Config
from config.model import LmdiData

warnings.filterwarnings("ignore", category=UserWarning, module="openpyxl.styles.stylesheet")

class DataProcess():
    """该类读取清洗生成的csv数据, 输出符合LMDI模型分析的数据
    """
    
    config: Config = Config.from_json()
    logger = logging.getLogger(f"CCR_LMDI.{__name__}")
    
    def __init__(self, number: int, type_: str = "all"):
        """初始化 DataProcess 实例
        Args:
            type_ (str): 需要分析的数据类别
        """
        
        self.column_need = self.config.column_need
        self.data_path: Path | None = None
        self.number = number
        self.type_ = type_
        self.date_: list[date] = list()
    
    
    def get_datapath_list(self) -> list[Path]:
        """遍历项目中的data文件夹, 提取待分析文件路径

        Returns:
            list[Path]: 包含待分析文件路劲的列表
            
        Raises:
            (ValueError, TypeError): 文件的路径不符合规范
            ValueError: 路径不是文件夹路径
        """
        
        try:
            dir_path: Path = Path(self.data_path)
        except (ValueError, TypeError) as e:
            raise e("文件输入和输出的路径不符合规范, 请重新输入")
        
        # 从项目默认的数据文件夹获取文件路径
        if dir_path.is_dir():
            data_list: list[Path] = list()
            for path in dir_path.rglob("*CCR*.csv"):
                data_list.append(path)
            
            self.logger.info(f"{dir_path.absolute()}中的待分析文件路径已提取完毕.")
            self.logger.info(f"一共提取到{len(data_list)}个文件.")
            return data_list
        else:
            raise ValueError("输入的路径不是包含数据的文件夹路径, 请重新输入")
        
    
    def filter_data(self, path: Path) -> LmdiData | None:
        """读取数据, 并按照要求进行筛选, 并存入 LMDI 数据类中

        Args:
            path (Path): 待读取的数据路径

        Returns:
            LmdiData | None: LMDI数据类实例 | 空值
            
        Raises:
            ValueError: 读取的数据中不存在'column_need'中的某列
        """
        
        data_df = pd.read_csv(path)
        
        if self.number == 1:
            try:
                data_df = data_df.loc[:, self.column_need]
            except ValueError:
                raise ValueError("配置文件的'column_need'包含数据不存在的列, 请核实！")
        elif self.number == 2:
            column_need = ["T-1日期", "责任单位", "工单小类"]
            try:
                data_df = data_df.loc[:, column_need]
            except ValueError:
                raise ValueError("需求的'column_need'包含数据不存在的列, 请核实代码！")
        
        # 检验当前读取的文件数据是否已经读取，防止读取重复文件
        data_df['T-1日期'] = pd.to_datetime(data_df["T-1日期"], format='mixed')
        date_ = data_df['T-1日期'].iloc[0].date()
        if date_ in self.date_:
            self.logger.info(f"当前日期的文件数据已经读取: {date_}, 跳过.")
            return None
        else:
            self.date_.append(date_)
        
        # 根据不同的类型需求，保存不同的数据
        if self.type_ == "all":
            lmdidata: LmdiData = LmdiData(
                type_ = self.type_,
                date_= date_,
                data = data_df
            )
        else:
            lmdidata: LmdiData = LmdiData(
                type_ = self.type_,
                date_ = date_,
                # 进线明细表格没有列的名称为'组织机构类型', 请注意
                data = data_df[data_df['组织机构类型'] == self.type_]
            )
            
        self.logger.info(f"{date_}数据读取筛选成功, 存入LmdiData类.")        
        return lmdidata
            
    
    def run(self, data_list: list[Path] | None = None) -> list[LmdiData]:
        """该类的主运行方法, 处理文件列表并返回标准化的LMDI数据

        Args:
            data_list (list[Path] | None, optional): 待分析文件路径的列表. Defaults to None.

        Returns:
            list[LmdiData]: 供LMDI分析的标准数据类列表
        """
        
        self.logger.info("=" * 50)
        self.logger.info("数据处理流程-开始")
        self.logger.info("=" * 50)
        
        if self.number == 1:
            self.logger.info("当前执行的是 '进行汇总'数据 流程")
            self.data_path = self.config.output_path["data_path"]
        elif self.number == 2:
            self.logger.info("当前执行的是 '进行明细'数据 流程")
            self.data_path = self.config.output_path["detail_path"]
        else:
            self.logger.error("传入DataProcess类的number参数非0或1, 请检查代码")
            raise
            
        # 检验是否有前置Excel文件转换流程, 如果没有则自提取文件路径
        if data_list is None:
            data_list = self.get_datapath_list()
        
        # 读取/筛选/保存数据
        lmdi_list: list[LmdiData] = list()
        for path in data_list:
            lmdidata = self.filter_data(path)
            
            if lmdidata:
                lmdi_list.append(lmdidata)
        
        self.logger.info("=" * 50)
        self.logger.info("数据处理流程-结束")
        self.logger.info("=" * 50)
        
        return lmdi_list    