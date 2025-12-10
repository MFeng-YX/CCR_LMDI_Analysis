import pandas as pd
import logging

from datetime import datetime, date
from pathlib import Path

from config.config import Config
from config.model import LmdiData


class DetailAnalysis():
    
    config: Config = Config.from_json()
    logger = logging.getLogger(f"CCR_LMDI.{__name__}")
    
    def __init__(self, summary: pd.DataFrame, lmdi_list: list[LmdiData]):
        self.summary: pd.DataFrame = summary
        self.top: int = self.config.analysis_params["top_detail"]
        self.lmdi_list = lmdi_list
        self.output_path: str = self.config.output_path['result_path']
        self.date_list: list[date] = list()
        self.content: list[str] = list()
        
    
    def __filter_need(self) -> list[str]:
        if self.top <= 0 or not isinstance(self.top, int):
            self.logger.error("配置文件中的'top_detail'参数配置错误,请检查.")
            raise
        
        summary = self.summary.sort_values(by='total_sum', ascending=False)
        unit_need: list[str] = summary['name'].head(self.top).tolist()
        
        return unit_need
        
        
    def single_analysis(self, unit_need: list[str], df_single: pd.DataFrame) -> pd.DataFrame:
        df = df_single.copy()
        df = df[df['责任单位'].isin(unit_need)]
        
        result = df.groupby(['责任单位', '工单小类', 'T-1日期']).size().rename("数量").reset_index()
        result = result.pivot(
            index = ['责任单位', '工单小类'],
            columns = 'T-1日期',
            values = '数量'
        )
        
        return result
        
    
    def rooling_ananlysis(self, unit_need: list[str]) -> pd.DataFrame:       
        results: list[pd.DataFrame] = []
        for l in self.lmdi_list:
            df_single = l.data
            df_single['T-1日期'] = df_single['T-1日期'].dt.date
            result: pd.DataFrame = self.single_analysis(unit_need, df_single)           
            results.append(result)
        
        result_df = pd.concat(results, join="outer", axis=1)
        result_df = result_df.loc[:, self.date_list]
        result_df = result_df.reset_index()
        
        return result_df
        
    
    def export_result(self, result_df: pd.DataFrame, unit_need: list[str]) -> None:
        try:
            path = Path(self.output_path)
        except (ValueError, TypeError) as e:
            raise e("文件输入和输出的路径不符合规范, 请重新输入")
        
        path = path / f"前{self.top}分公司CCR分析结果_{datetime.now().strftime("%m-%d")}"
        path.mkdir(parents=True, exist_ok=True)
        
        rank = 1
        for u in unit_need:
            df = result_df[result_df['责任单位'] == u]
            
            if not df.empty:
                df['总和'] = df.loc[:, self.date_list].sum(axis=1)
                df['占比'] = round(df['总和'] / df['总和'].sum() * 100, 3)
                df = df.sort_values(by='总和', ascending=False)
                
                col = '工单小类'
                company = (f'\n{rank}-{u}({self.date_list[0]}->{self.date_list[-1]})排名前5的工单小类类型为:\n')
                rows_show = min(5, df.shape[0])
                for cnt in range(rows_show):
                    company += f'\t{cnt+1}.{df[col].iloc[cnt]}: {df['占比'].iloc[cnt]}%\n'
                
                self.content.append(company)
            else:
                content = f'\n{rank}-{u}数据缺失, 该分公司 进线明细中的责任单位类型与进线汇总的组织机构类型不一致, 请检查核实\n'
                self.content.append(content)
                
            rank += 1
        
        file_path = path / f"前{self.top}分公司CCR分析结果.txt"
        result = ''.join(self.content)
        with open(str(file_path.resolve()), mode='w', encoding='utf-8') as writer:
                writer.write(result)
        
        return None
        
        
    def run(self):
        self.logger.info("="*50)
        self.logger.info("TOP分公司CCR分析流程-开始")
        self.logger.info("="*50)   
        
        for l in self.lmdi_list:
            self.date_list.append(l.date_)
        self.date_list.sort()     
        
        unit_need = self.__filter_need()
        result_df = self.rooling_ananlysis(unit_need)
        
        self.export_result(result_df, unit_need)
        
        self.logger.info("="*50)
        self.logger.info("TOP分公司CCR分析流程-结束")
        self.logger.info("="*50) 