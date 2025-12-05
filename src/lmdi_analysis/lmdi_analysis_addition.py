import pandas as pd
import logging
import numpy as np

from pathlib import Path
from config.config import Config
from datetime import date, datetime


class LmdiAnalysisAddition():
    """该类对数据进行 LMDI-I 分析, 输出LMDI加法模型分析结果
    """
    
    config: Config = Config.from_json()
    logger = logging.getLogger(f"CCR_LMDI.{__name__}")
    
    def __init__(self):
        """初始化 LmdiAnalysisAddition 实例
        """
        
        self.unit: int = self.config.analysis_params['ratio_unit']
        self.top_n: int = self.config.analysis_params['top_n']
        self.output_path = self.config.output_path["result_path"]
        
    
    def log_mean(self, x0: float, xT: float) -> float:
        """计算对数平均值

        Args:
            x0 (float): 基期数据值
            xT (int): 报告期数据值

        Returns:
            float: 对数平均值
        """
        
        if abs(x0 - xT) < 1e-8:  # 放宽阈值到1e-8
            return (x0 + xT) / 2.0
        
        # 避免极值导致数值溢出
        if x0 < 1e-12 or xT < 1e-12:
            return 0.0
        
        # 使用高精度计算
        try:
            return (xT - x0) / (np.log(xT) - np.log(x0))
        except (ZeroDivisionError, RuntimeWarning):
            return (x0 + xT) / 2.0
        
        
    def single_day_calculate(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算单天该数据表的CCR率值、业务量权重、加权值

        Args:
            ccr_df (pd.DataFrame): 单天的数据表

        Returns:
            pd.DataFrame: 输出后的数据表
        """
        df = df[(df['等效业务量'] > 0) & (df['进线量'] > 0)].copy()
        ccr_df = df.copy()
        
        ccr_df.loc[:, "ccr"] = ccr_df['进线量'] / ccr_df['等效业务量'] * self.unit
        total_sum = ccr_df['等效业务量'].sum()
        ccr_df.loc[:, 'weight'] = ccr_df['等效业务量'] / total_sum
        ccr_df.loc[:, 'weighted_value'] = ccr_df['weight'] * ccr_df['ccr']
        
        return ccr_df
    
    
    def decompose_single_period(
        self,
        df_base: pd.DataFrame,
        df_current: pd.DataFrame,
        date_base: date,
        date_current: date
    ) -> pd.DataFrame:
        """单期 LMDI 加法模型分解(核心算法)

        Args:
            df_base (pd.DataFrame): 基期数据
            df_current (pd.DataFrame): 报告期数据
            date_base (date): 基期日期
            date_current (date): 报告期日期

        Returns:
            pd.DataFrame: 分析结果
        """
        
        self.logger.info(f"{date_base} -> {date_current} 分解计算")
        
        # 计算单天的数据
        df_base = self.single_day_calculate(df_base)
        df_current = self.single_day_calculate(df_current)

        # 合并两天的数据
        column_on = [
            "组织机构名称",
            "组织机构编码",
            "组织机构类型",
            "省区名称",
            "中心名称",
            "分公司名称",
        ]
        df_merged = pd.merge(
            df_base, df_current,
            how = "inner",
            on=column_on,
            suffixes=['_base', '_current']
        )
        
        # 计算大盘的CCR
        ccr_base = df_merged['weighted_value_base'].sum()
        ccr_current = df_merged['weighted_value_current'].sum()
        delta_ccr_total = ccr_current - ccr_base
        
        df_merged['L_weight'] = df_merged.apply(
            lambda row: self.log_mean(row.weighted_value_base, row.weighted_value_current), 
            axis=1
        )
        
        self.logger.info(f"大盘的破损变化: {ccr_base:.4f} -> {ccr_current:.4f}(∆={delta_ccr_total:.6f})")
        
        # 计算每一个单位的贡献
        result: list[dict[str, any]] = []
        
        for row in df_merged.itertuples():           
            unit = row.组织机构名称
            
            # ccr效应
            ccr_ratio = row.ccr_current / (row.ccr_base + 1e-12)
            ccr_effect = (row.L_weight * np.log(ccr_ratio))
            
            # 权重效应
            weight_ratio = row.weight_current / (row.weight_base + 1e-12)
            weight_effect = row.L_weight * np.log(weight_ratio)
            
            # 总贡献
            total_contribution = ccr_effect + weight_effect
            
            # 相对贡献率:
            if abs(delta_ccr_total) > 1e-10:
                relative_contribution = (total_contribution / delta_ccr_total) * 100
            else:
                relative_contribution = 0.0
                
            result.append({
                "name": unit,
                "coding": row.组织机构编码,
                "省区名称": row.省区名称,
                "中心名称": row.中心名称,
                "分公司名称": row.分公司名称,
                "date_base": date_base,
                "date_current": date_current,
                "ccr_base": row.ccr_base,
                "ccr_current": row.ccr_current,
                "weight_base": row.weight_base,
                "weight_current": row.weight_current,
                "L_weight": row.L_weight,
                "ccr_effect": ccr_effect,
                "weight_effect": weight_effect,
                "total_contribution": total_contribution,
                "relative_contribution": relative_contribution,
                "delta_ccr_total": delta_ccr_total,
                "weighted_value_current": row.weighted_value_current
            })
            
        result_df = pd.DataFrame(result)
        
        # 检验残差
        sum_contribution = result_df["total_contribution"].sum()
        residual = delta_ccr_total - sum_contribution
        
        if abs(residual) > 1e-8:
            self.logger.warning(f"残差验证不通过, 残差为: {residual: .8e}, 请检查计算\n")
        else:
            self.logger.info(f"残差验证通过, 残差为: {residual: .8e}\n")
            
        return result_df
    
    
    def rooling_decompose(self, data: dict[date, pd.DataFrame]) -> pd.DataFrame:
        """逐日滚动 LMDI 分解(核心功能)

        Args:
            data (dict[date, pd.DataFrame]): 每一日对应的数据字典

        Returns:
            pd.DataFrame: 包含所有日期的分解结果
            
        Raises:
            ValueError: 表示data没有足够天数的数据
            RuntimeError: 如果all_result为空, 则表示没有成功计算任何一个周期
        """
        
        length = len(data.keys())
        if length < 2:
            raise ValueError(f"至少需要两天的数据, 现在只有{length}天的数据.")
        
        date_all = sorted(data.keys())
        self.logger.info(f"开始进行日期滚动分解: {date_all[0]} -> {date_all[-1]}")
        
        all_result: list[pd.DataFrame] = list()
        # 逐日滚动计算
        for i in range(1, length):
            date_base = date_all[i-1]
            date_current = date_all[i]
            
            self.logger.info(f"第{i} / {length-1}期 计算中:")
            
            df_base = data[date_base]
            df_current = data[date_current]
            
            result = self.decompose_single_period(
                df_base,
                df_current,
                date_base,
                date_current
            )
            
            result["days_diff"] = (date_current - date_base).days
            
            all_result.append(result)
            print(len(result))
            
        if not all_result:
            raise RuntimeError("没有成功计算任何一期计算结果")
        
        final_results = pd.concat(all_result, ignore_index=True, axis=0)
        
        final_results["contribution_rank"] = (final_results
                         .groupby("date_current")["total_contribution"]
                         .rank(method="dense", ascending=False))

        self.logger.info(f"逐日滚动分解完成，共 {final_results.shape[0]} 条记录")
        
        return final_results
    
    
    def summarize_by_unit(self, final_results: pd.DataFrame) -> pd.DataFrame:
        """按分析单位汇总分析结果(识别长期重点单位)

        Args:
            final_results (pd.DataFrame): 最终输出的分析结果

        Returns:
            pd.DataFrame: 单位汇总DataFrame
        """
        
        summary = final_results.groupby(["name", "coding", "省区名称", "中心名称", "分公司名称"]).agg({
            'total_contribution': ['sum', 'mean', 'std'],
            'ccr_effect': ['sum', 'mean'],
            'weight_effect': ['sum', 'mean'],
            'relative_contribution': 'mean',
            'L_weight': 'mean',
            'date_current': 'count'
        })
        
        summary.columns = [
            'total_sum', 'total_mean', 'total_std',
            'ccr_sum', 'ccr_mean',
            'weight_sum', 'weight_mean',
            'relative_mean',
            'L_weight_mean',
            'calculated_days'            
        ]
        
        # 计算变异系数
        summary["cv"] = summary["total_std"] / abs(summary["total_mean"]) * 100
        
        # 按照总贡献进行排序
        summary = summary.sort_values(by="total_sum", ascending=False)
        
        # 增加排名
        summary = summary.reset_index()
        summary["rank"] = summary.index + 1
        
        # 给中心添加标签
        def label_center(row: pd.Series) -> str:
            if row["total_sum"] > 0:
                if row["ccr_sum"] > 0 and row["weight_sum"] > 0:
                    return "膨胀恶化型"
                elif row["ccr_sum"] > 0:
                    return "恶化龙头型"
                else:
                    return "权重上升抵消型"
            else:
                if row["ccr_sum"] < 0:
                    return "改善型"
                else:
                    return "权重下降型"
        
        summary['unit_type'] = summary.apply(label_center, axis=1)
        
        self.logger.info("汇总完成")
        
        return summary.head(self.top_n) if self.top_n > 0 else summary
    
    
    def export_results(self, final_results: pd.DataFrame, summary: pd.DataFrame, type_: str) -> None:
        """将所有日期分解结果汇总表和top单位汇总表结果进行输出

        Args:
            final_results (pd.DataFrame): 所有日期分解结果
            summary (pd.DataFrame): top单位汇总结果
            
        Raises:
            (TypeError, ValueError): config中配置的输出路径不符合规范, 无法转换成Path对象
        """
        
        try:
            path = Path(self.output_path)
        except (TypeError, ValueError) as e:
            raise e("config中配置的输出路径不符合规范")
        
        # 确保目录存在
        path = path / f"{type_}_分解结果_{datetime.now().strftime("%m-%d")}"
        path.mkdir(parents=True, exist_ok=True) 
        
        datelist: list[date] = sorted(final_results['date_current'].unique())
        
        for date_ in datelist:
            date_path = path / f"{type_}_{date_.strftime("%m-%d")}.xlsx"
            
            mask = final_results['date_current'] == date_
            date_data = final_results[mask]
            
            # print(len(final_results))
            # print(date_data['coding'].is_unique)
            # print(len(date_data), len(date_data["coding"].unique()))
            with pd.ExcelWriter(date_path, engine="openpyxl") as writer:
                date_data.to_excel(
                    writer,
                    sheet_name="单日分解结果",
                    index=False
                )
                    
                 # 透视表
                pivot_rate = date_data.pivot(
                    columns="date_current",
                    index=['name', 'coding'],
                    values="ccr_effect"
                )
                pivot_rate.to_excel(writer, sheet_name="ccr效应")
                
                pivot_weight = date_data.pivot(
                    columns="date_current",
                    index=['name', 'coding'],
                    values="weight_effect"
                )
                pivot_weight.to_excel(writer, sheet_name="权重效应")
                
                pivot_contribution = date_data.pivot(
                    columns="date_current",
                    index=['name', 'coding'],
                    values="total_contribution"
                )
                pivot_contribution.to_excel(writer, sheet_name="总贡献")
                
        summary_path = path / f"{type_}top分解结果.xlsx" 
        
        with pd.ExcelWriter(summary_path, engine='openpyxl') as writer:
            summary.to_excel(writer, sheet_name='top结果汇总表', index=False)
            
            overview = final_results.groupby("date_current").agg({
                "delta_ccr_total": "first",
                "total_contribution": "sum",
                "weighted_value_current": "sum"
            })
            overview["residual_check"] = (overview["delta_ccr_total"] - overview["total_contribution"]) * 1e+8
            
            overview.to_excel(writer, sheet_name="大盘ccr概览", index=False)
            
        self.logger.info("分析结果全部保存成功")
        
        
    def run(self, type_: str, data: dict[date, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame]:
        """该类的主运行方法, 输入数据字典类型, 对该类型数据进行LMDI加法模型分解分析, 并把结果输出.

        Args:
            type_ (str): 当前分析的类型
            date (dict[date, pd.DataFrame]): 该类型的数据字典

        Returns:
            tuple[pd.DataFrame, pd.DataFrame]: 元组[所有日期分解结果, top单位分解结果]
        """
        
        self.logger.info("="*50)
        self.logger.info("LMDI 加法模型 分析流程开始")
        self.logger.info("="*50)
        
        final_results = self.rooling_decompose(data)
        
        summary = self.summarize_by_unit(final_results)
        
        self.export_results(final_results, summary, type_)
        
        self.logger.info("="*50)
        self.logger.info("LMDI 加法模型 分析流程完成")
        self.logger.info("="*50)
        
        return (final_results, summary)