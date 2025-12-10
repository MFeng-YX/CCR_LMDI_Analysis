import logging
import pandas as pd

from datetime import date, datetime
from pathlib import Path

from config.config import Config
from config.model import LmdiData
from src.lmdi_analysis.lmdi_analysis_addition import LmdiAnalysisAddition
from src.data_process.data_process import DataProcess
from src.data_process.excel_to_csv import ExcelToCsv
from src.visualization.lmdi_visualizer import LMDIResultVisualizer
from src.detail_analysis.detail_analysis import DetailAnalysis


class LmdiProcess():
    """该类实现LMDI模型分析的主流程
    """

    config: Config = Config.from_json()
    logger = logging.getLogger(f"CCR_LMDI.{__name__}")
    
    def __init__(self, convert_need: str):
        """初始化LmdiProcess实例
        """
        
        self.convert_need = convert_need
        self.type_name = self.config.type_name
        
        
    def visual_export(self, final_results, summary, type_: str) -> None:
        output_dir = Path(self.config.output_path['result_path']) / f"{type_}_可视化结果_{datetime.now().strftime("%m-%d")}"
        
        lmdivisualizer: LMDIResultVisualizer = LMDIResultVisualizer(final_results, summary)
        
        lmdivisualizer.create_dashboard(output_dir=output_dir)
        
        return None
        
    
    def run(self, dir_path: str | None = None) -> None:
        """LMDI模型的主运行方法, 转换数据, 读取数据, 清洗数据, 对数据进行LMDI模型分解

        Args:
            dir_path (str | None, optional): 数据文件夹路径. Defaults to None.
        """
        
        self.logger.info("程序开始运行\n")
        
        # 判断是否需要进行数据转换
        if self.convert_need == "yes" and dir_path:
            # Excel转csv
            data_conversion: ExcelToCsv = ExcelToCsv(dir_path, 1)
            data_list = data_conversion.run()
            
            detail_conversion: ExcelToCsv = ExcelToCsv(dir_path, 2)
            detail_list = detail_conversion.run()
            
            # 数据清洗并存入LMDI标准类
            data_process: DataProcess = DataProcess(1)
            lmdi_list_1: list[LmdiData] = data_process.run(data_list=data_list)
            
            detail_process: DataProcess = DataProcess(2)
            lmdi_list_2: list[LmdiData] = detail_process.run(data_list=detail_list)
            
            # 进行LMDI加法模型分析
            for type_ in self.type_name:
                
                self.logger.info(f"现在正在分析-{type_}-类型\n")
                
                data: dict[date, pd.DataFrame] = {
                    lmdi.date_: lmdi.data[lmdi.data["组织机构类型"] == type_]
                    for lmdi in lmdi_list_1
                }
                lmdianalysis: LmdiAnalysisAddition = LmdiAnalysisAddition()
                final_results, summary = lmdianalysis.run(type_, data)
            
                # 进行可视化展示
                self.visual_export(final_results, summary, type_)
                
                if type_ == '分公司':
                    summary_detail = summary.copy()            
                    detailanalysis: DetailAnalysis = DetailAnalysis(summary_detail, lmdi_list_2)
                    detailanalysis.run()
            
        
        else:
            data_process: DataProcess = DataProcess(1)
            lmdi_list_1: list[LmdiData] = data_process.run()
            
            detail_process: DataProcess = DataProcess(2)
            lmdi_list_2: list[LmdiData] = detail_process.run()
            
            # 进行LMDI加法模型分析
            for type_ in self.type_name:
                
                self.logger.info(f"现在正在分析-{type_}-类型\n")
                
                data: dict[date, pd.DataFrame] = {
                    lmdi.date_: lmdi.data[lmdi.data["组织机构类型"] == type_]
                    for lmdi in lmdi_list_1
                }
                lmdianalysis: LmdiAnalysisAddition = LmdiAnalysisAddition()
                final_results, summary = lmdianalysis.run(type_, data)
                print(type(final_results['date_current'].iloc[0]))
                
                # 进行可视化展示
                self.visual_export(final_results, summary, type_)

                if type_ == '分公司':
                    summary_detail = summary.copy()            
                    detailanalysis: DetailAnalysis = DetailAnalysis(summary_detail, lmdi_list_2)
                    detailanalysis.run()
           
        
        self.logger.info("程序运行结束")