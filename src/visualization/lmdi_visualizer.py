# -*- coding: utf-8 -*-
"""
LMDI Result Visualizer —— 原生适配 lmdi_analysis_addition.py 的输出格式
不进行字段重命名，直接使用原始列名
"""

# 1. --- 首先，导入所有必要的库 ---
# 这些 import 可能会间接影响 matplotlib 的 rcParams，所以先导入
import re
import pandas as pd
import logging
from pathlib import Path
from typing import Optional
import warnings
warnings.filterwarnings('ignore')

# *** 关键步骤 1: 导入 matplotlib 和 pyplot ***
# 注意：这里只导入，不设置 rcParams
import matplotlib
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

# *** 关键步骤 2: 导入 seaborn 并进行设置 ***
# 这是可能覆盖 rcParams 的源头
import seaborn as sns
sns.set_style("whitegrid")
sns.set_palette("husl")

# *************************************************************************
# *** 关键步骤 3: 在所有可能导致 rcParams 改变的操作之后，强制设置！！ ***
# *************************************************************************
# 使用 matplotlib.rcParams 而非 plt.rcParams 以确保全局生效
matplotlib.rcParams['font.sans-serif'] = ['SimHei']  # <-- 强制设置为黑体
matplotlib.rcParams['axes.unicode_minus'] = False    # <-- 强制解决负号问题

# --- 设置图表清晰度 ---
matplotlib.rcParams['figure.dpi'] = 300
matplotlib.rcParams['savefig.dpi'] = 300

# --- 打印确认信息 (强烈建议保留，用于最终验证) ---
print("--- 已强制设置 Matplotlib 字体 (最终确认) ---")
print(f"font.sans-serif: {matplotlib.rcParams['font.sans-serif']}")
print(f"axes.unicode_minus: {matplotlib.rcParams['axes.unicode_minus']}")
print("----------------------------------------")


class LMDIResultVisualizer:
    """
    可视化 LmdiAnalysisAddition 分析结果。

    此类接收来自 `rolling_decompose` 和 `summarize_by_unit` 的结果，
    并提供多种方法来生成专业图表。

    Attributes:
        results (pd.DataFrame): 逐日分解结果数据副本。
        summary (pd.DataFrame): 单位汇总结果数据副本。
        fig_width (int): 图表宽度（英寸）。
        fig_height (int): 图表高度（英寸）。
        dpi (int): 图表分辨率。
        save_format (str): 图像保存格式，支持 'png' 或 'svg'。

    Args:
        final_results (pd.DataFrame): 来自 `rolling_decompose` 的逐日分解结果。
            必须包含列: 'name', 'date_current', 'ccr_base', 'ccr_current',
            'ccr_effect', 'weight_effect', 'total_contribution', 'delta_ccr_total'。
        summary (pd.DataFrame): 来自 `summarize_by_unit` 的单位汇总结果。
            必须包含列: 'name', 'unit_type', 'total_sum', 'total_mean', 'cv', 'L_weight_mean'。
        fig_width (int, optional): 输出图表的宽度（英寸）。默认为 15。
        fig_height (int, optional): 输出图表的高度（英寸）。默认为 10。
        dpi (int, optional): 输出图表的分辨率。默认为 500。
        save_format (str, optional): 保存图像的格式，支持 'png' 或 'svg'。默认为 'svg'。
    """
    
    logger = logging.getLogger(f"CCR_LMDI.{__name__}")

    def __init__(
        self,
        final_results: pd.DataFrame,
        summary: pd.DataFrame,
        fig_width: int = 15,
        fig_height: int = 10,
        dpi: int = 500,
        save_format: str = 'svg'
    ):
        """初始化 LMDIResultVisualizer 实例。"""
        # 直接使用原始字段，不做 rename
        self.results = final_results.copy()
        self.summary = summary.copy()

        # 验证必要字段是否存在
        required_results_cols = {
            'name', 'date_current', 'ccr_base', 'ccr_current',
            'ccr_effect', 'weight_effect', 'total_contribution', 'delta_ccr_total'
        }
        required_summary_cols = {
            'name', 'unit_type', 'total_sum', 'total_mean', 'cv', 'L_weight_mean'
        }

        if not required_results_cols.issubset(self.results.columns):
            missing = required_results_cols - set(self.results.columns)
            raise ValueError(f"final_results 缺少字段: {missing}")
        if not required_summary_cols.issubset(self.summary.columns):
            missing = required_summary_cols - set(self.summary.columns)
            raise ValueError(f"summary 缺少字段: {missing}")

        # 确保日期列只保留日期部分
        if 'date_current' in self.results.columns:
            self.results['date_current'] = pd.to_datetime(self.results['date_current']).dt.date
        
        self.fig_width = fig_width
        self.fig_height = fig_height
        self.dpi = dpi
        self.save_format = save_format

        self.logger.info("✅ LMDIResultVisualizer 初始化成功（原生字段模式）")

    def _save_figure(self, fig: plt.Figure, filename: str, output_dir: str = 'charts') -> None:
        """
        保存 matplotlib 图形到指定目录。

        Args:
            fig (matplotlib.figure.Figure): 要保存的图形对象。
            filename (str): 不带扩展名的文件名。
            output_dir (str, optional): 输出目录。默认为 'charts'。
        """
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        filepath = Path(output_dir) / f"{filename}.{self.save_format}"
        fig.savefig(filepath, dpi=self.dpi, bbox_inches='tight', facecolor='white')
        self.logger.info(f"📊 图表已保存: {filepath.absolute()}")

    def plot_total_rate_trend(self, output_dir: str = 'charts') -> plt.Figure:
        """
        生成大盘 CCR 趋势图（双轴）。

        绘制大盘累计 CCR 变化曲线和每日变化量柱状图，用于分析整体趋势。

        Args:
            output_dir (str, optional): 输出目录。默认为 'charts'。

        Returns:
            plt.Figure: 生成的 matplotlib 图形对象。
        """
        overview = self.results.groupby('date_current').agg({
            'delta_ccr_total': 'first'
        }).reset_index()
        overview['R_total'] = overview['delta_ccr_total'].cumsum()
        overview['daily_change'] = overview['delta_ccr_total']

        fig, ax1 = plt.subplots(figsize=(self.fig_width, self.fig_height))
        color = 'tab:red'
        ax1.set_xlabel('日期', fontsize=12)
        ax1.set_ylabel('大盘CCR (单位)', color=color, fontsize=12)
        ax1.plot(overview['date_current'], overview['R_total'], color=color, marker='o', linewidth=2)
        ax1.tick_params(axis='y', labelcolor=color)
        
        # 设置日期格式，只显示月-日
        ax1.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d'))

        ax2 = ax1.twinx()
        color = 'tab:blue'
        ax2.set_ylabel('每日变化量 (ΔR)', color=color, fontsize=12)
        ax2.bar(overview['date_current'], overview['daily_change'], color=color, alpha=0.4)
        ax2.axhline(0, color='black', linestyle='--', linewidth=1)
        ax2.tick_params(axis='y', labelcolor=color)

        plt.title('大盘CCR变化趋势分析', fontsize=16, fontweight='bold', pad=20)
        plt.xticks(rotation=45)
        plt.tight_layout()
        self._save_figure(fig, '01_大盘CCR趋势', output_dir)
        return fig

    def plot_waterfall(
        self, 
        selected_date: Optional[pd.Timestamp] = None, 
        output_dir: str = 'charts',
        generate_all: bool = True
    ) -> Optional[plt.Figure]:
        """
        生成瀑布图（单日贡献分解）。
        
        展示选定日期或所有日期各单位的贡献分解情况，按贡献大小排序。当 generate_all=True 时，
        会为数据集中的每个日期生成独立的瀑布图。

        Args:
            selected_date (Optional[pd.Timestamp], optional): 
                指定的分析日期。如果为 None 且 generate_all=False，则自动选择变化量最大的日期。
                当 generate_all=True 时，此参数将被忽略。默认为 None。
            output_dir (str, optional): 输出目录。默认为 'charts'。
            generate_all (bool, optional): 
                是否生成所有日期的瀑布图。为 True 时，会遍历数据集中所有日期分别生成图表。
                默认为 False。

        Returns:
            Optional[plt.Figure]: 当 generate_all=False 时返回生成的图形对象；当 generate_all=True 
                时返回 None（因为生成了多个图形）。

        Raises:
            ValueError: 当指定日期无数据时抛出异常。
        """
        # 获取所有需要处理的日期
        if generate_all:
            # 生成所有日期的瀑布图
            dates_to_process = sorted(self.results['date_current'].unique())
            self.logger.info(f"📅 开始生成 {len(dates_to_process)} 个日期的瀑布图...")
        else:
            # 单个日期模式：保持原有逻辑
            if selected_date is None:
                date_stats = self.results.groupby('date_current')['delta_ccr_total'].first()
                selected_date = date_stats.abs().idxmax()
            dates_to_process = [selected_date]
        
        # 遍历处理每个日期
        generated_figs = []
        for date in dates_to_process:
            day_data = self.results[self.results['date_current'] == date].copy()
            
            if day_data.empty:
                if generate_all:
                    self.logger.warning(f"⚠️  跳过 {date}：无数据")
                    continue
                else:
                    raise ValueError(f"无 {selected_date} 的数据")
            
            # 筛选并排序：恶化（>0）前20 和 改善（<0）前20
            top_deteriorating = day_data[day_data['total_contribution'] > 0].nlargest(20, 'total_contribution')
            top_improving = day_data[day_data['total_contribution'] < 0].nsmallest(20, 'total_contribution')
            
            filtered_day_data = pd.concat([top_deteriorating, top_improving]).sort_values(
                by='total_contribution', ascending=True
            )
            centers = filtered_day_data['name'].tolist()
            contributions = filtered_day_data['total_contribution'].tolist()
            
            # 计算累积值
            cumul = [0]
            for i in range(len(contributions) - 1):
                cumul.append(cumul[-1] + contributions[i])
            total = sum(contributions)
            
            # 创建图形
            fig, ax = plt.subplots(figsize=(self.fig_width, max(6, len(centers) * 0.45)))
            colors = ['red' if x > 0 else 'green' for x in contributions]
            
            for i, (center, contrib, left_val) in enumerate(zip(centers, contributions, cumul)):
                ax.barh(i, contrib, left=left_val, color=colors[i], alpha=0.7, height=0.5)
                ax.text(left_val + contrib / 2, i, f'{contrib:+.4f}',
                        ha='center', va='center', fontsize=9,
                        color='white' if abs(contrib) > 0.001 else 'black')
            
            # 添加总变化柱
            ax.barh(len(centers), total, left=0, color='blue', alpha=0.6, height=0.5)
            ax.text(total / 2, len(centers), f'总变化\n{total:+.4f}',
                    ha='center', va='center', fontweight='bold', color='white')
            
            ax.set_yticks(list(range(len(centers) + 1)))
            ax.set_yticklabels(centers + ['大盘'])
            ax.set_xlabel('贡献值 (ΔR)', fontsize=12)
            ax.set_title(f'CCR变化瀑布图 ({date.strftime("%Y-%m-%d")})\n基期→报告期', fontsize=14, pad=20)
            ax.axvline(0, color='black', linestyle='--', linewidth=1)
            plt.tight_layout()
            
            # 生成文件名
            filename = f'02_瀑布图_{date.strftime("%Y%m%d")}'
            self._save_figure(fig, filename, output_dir)
            
            generated_figs.append(fig)
            
            # 批量模式时关闭图形以释放内存
            if generate_all:
                plt.close(fig)
        
        # 根据模式返回结果
        if generate_all:
            self.logger.info(f"✅ 已生成 {len(generated_figs)} 张瀑布图至 {output_dir}/")
            return None
        else:
            return generated_figs[0] if generated_figs else None

    def plot_top_centers_trend(self, top_n: int = 6, output_dir: str = 'charts') -> plt.Figure:
        """
        生成 Top N 单位贡献时序图。

        展示贡献总和最高的前 N 个单位的每日贡献变化趋势。

        Args:
            top_n (int, optional): 显示贡献总和最高的前 N 个单位。默认为 5。
            output_dir (str, optional): 输出目录。默认为 'charts'。

        Returns:
            plt.Figure: 生成的 matplotlib 图形对象。
        """
        top_units = self.summary.head(top_n)['name'].tolist()
        fig, ax = plt.subplots(figsize=(self.fig_width, self.fig_height))
        for idx, unit in enumerate(top_units):
            df = self.results[self.results['name'] == unit].sort_values('date_current')
            total_contrib = df['total_contribution'].sum()
            ax.plot(df['date_current'], df['total_contribution'],
                    marker='o', linewidth=2, label=f'{unit} (Σ={total_contrib:.4f})')
        ax.axhline(0, color='black', linestyle='--')
        ax.legend(bbox_to_anchor=(1.05, 1), loc='upper left')
        ax.set_title(f'TOP {top_n} 单位贡献时序分析')
        
        # 设置日期格式，只显示月-日
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d'))
        plt.xticks(rotation=45)
        plt.tight_layout()
        self._save_figure(fig, f'03_TOP{top_n}单位时序图', output_dir)
        return fig

    def plot_center_scatter_matrix(self, output_dir: str = 'charts') -> plt.Figure:
        """
        生成单位影响力-稳定性分析矩阵散点图。

        通过平均贡献和变异系数分析单位类型特征，气泡大小反映业务规模。

        Args:
            output_dir (str, optional): 输出目录。默认为 'charts'。

        Returns:
            plt.Figure: 生成的 matplotlib 图形对象。
        """
        fig, ax = plt.subplots(figsize=(self.fig_width, self.fig_height))
        x = self.summary['total_mean']
        y = self.summary['cv'].fillna(0)
        sizes = self.summary['L_weight_mean'] * 200
        types = self.summary['unit_type']

        type_color_map = {
            '恶化龙头型': 'red',
            '膨胀恶化型': 'darkorange',
            '权重上升抵消型': 'purple',
            '改善型': 'green',
            '权重下降型': 'gray'
        }
        colors = [type_color_map.get(t, 'black') for t in types]

        ax.scatter(x, y, s=sizes, c=colors, alpha=0.6, edgecolors='k')

        # 标注 TOP5
        for _, row in self.summary.head(5).iterrows():
            ax.annotate(row['name'], (row['total_mean'], row['cv']),
                        xytext=(5, 5), textcoords='offset points', fontweight='bold')
            
        for _, row in self.summary.tail(5).iterrows():
            ax.annotate(row['name'], (row['total_mean'], row['cv']),
                        xytext=(5, 5), textcoords='offset points', fontweight='bold')

        ax.axvline(0, color='black', linestyle='--')
        ax.set_xlabel('平均每日贡献 (ΔR)')
        ax.set_ylabel('变异系数 (稳定性)')
        ax.set_title('单位影响力-稳定性分析矩阵\n(气泡大小 ∝ 业务规模)')
        ax.grid(True, alpha=0.3)

        # 图例
        from matplotlib.patches import Patch
        legend_elements = [
            Patch(facecolor=color, alpha=0.6, label=label)
            for label, color in type_color_map.items()
        ]
        ax.legend(handles=legend_elements, title='单位类型', loc='upper right')
        plt.tight_layout()
        self._save_figure(fig, '04_单位类型散点矩阵', output_dir)
        return fig

    def plot_effect_decomposition(self, output_dir: str = 'charts') -> plt.Figure:
        """
        生成效应分解时间演变堆叠面积图。

        展示 CCR 效应和权重效应随时间的累积变化情况。

        Args:
            output_dir (str, optional): 输出目录。默认为 'charts'。

        Returns:
            plt.Figure: 生成的 matplotlib 图形对象。
        """
        effect_df = self.results.groupby('date_current')[['ccr_effect', 'weight_effect']].sum().reset_index()
        x = effect_df['date_current']
        y1 = effect_df['ccr_effect']
        y2 = effect_df['weight_effect']

        fig, ax = plt.subplots(figsize=(self.fig_width, self.fig_height))
        ax.fill_between(x, 0, y1, color='red', alpha=0.6, label='CCR效应')
        ax.fill_between(x, y1, y1 + y2, color='blue', alpha=0.6, label='权重效应')
        ax.plot(x, y1 + y2, color='black', linewidth=2, marker='o', label='总变化')
        ax.axhline(0, color='black', linestyle='--')
        ax.set_title('效应分解时间演变分析')
        ax.set_xlabel('日期')
        ax.set_ylabel('累积效应 (ΔR)')
        ax.legend()
        
        # 设置日期格式，只显示月-日
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d'))
        plt.xticks(rotation=45)
        plt.tight_layout()
        self._save_figure(fig, '05_效应分解堆叠图', output_dir)
        return fig

    def plot_contribution_heatmap(
        self,
        top_k: int = 15,
        output_dir: str | Path = 'charts'
    ) -> plt.Figure:
        """
        生成单位贡献度热力图。

        通过颜色矩阵展示 top_k 个重要单位在不同日期的贡献值分布。

        Args:
            top_k (int, optional): 选择贡献绝对值最大的前 k 个单位。默认为 12。
            output_dir (str or Path, optional): 输出目录。默认为 'charts'。

        Returns:
            plt.Figure: 生成的 matplotlib 图形对象。
        """
        # 统一路径类型
        output_dir = Path(output_dir)

        # 确保目录存在（预防FileNotFoundError）
        output_dir.mkdir(parents=True, exist_ok=True)

        # 创建数据透视表
        pivot = self.results.pivot_table(
            index='date_current',
            columns='name',
            values='total_contribution',
            fill_value=0
        )

        # 选择贡献绝对值最大的 top_k 个单位
        unit_importance = pivot.abs().sum().sort_values(ascending=False)
        top_units = unit_importance.head(top_k).index
        pivot = pivot[top_units]

        # 动态调整图形大小
        fig_width = max(12, len(top_units) * 0.9)
        fig_height = max(6, len(pivot) * 0.35)

        fig, ax = plt.subplots(figsize=(fig_width, fig_height))

        # 创建热力图
        heatmap = sns.heatmap(
            pivot.T,
            cmap='RdBu_r',
            center=0,
            annot=True,
            fmt='.2f',
            linewidths=0.5,
            linecolor='lightgray',
            cbar_kws={'label': '贡献值 (ΔR)'},
            ax=ax,
            robust=True
        )

        # 优化标题和标签
        ax.set_title('单位贡献度热力图（红=恶化，蓝=改善）', fontsize=14, pad=20)
        ax.set_xlabel('日期', fontsize=11)
        ax.set_ylabel('单位名称', fontsize=11)

        # 智能旋转x轴标签（避免重叠）
        plt.setp(ax.get_xticklabels(), rotation=45, ha='right')
        plt.setp(ax.get_yticklabels(), rotation=0)

        # 安全文件名（解决中文/特殊字符问题）
        safe_filename = re.sub(r'[\\/*?:"<>|]', "_", '06_贡献度热力图')

        # 保存图形
        filepath = output_dir / f"{safe_filename}.{self.save_format}"
        plt.savefig(filepath, bbox_inches='tight', dpi=self.dpi)
        self.logger.info(f"✅ 贡献度热力图已保存至: {filepath.absolute()}")

        plt.close(fig)  # 释放内存
        return fig

    def plot_pareto_analysis(self, output_dir: str = 'charts') -> plt.Figure:
        """
        生成帕累托分析图（排列图）。

        识别对总变化贡献最大的关键单位，并绘制累积贡献率曲线。

        Args:
            output_dir (str, optional): 输出目录。默认为 'charts'。

        Returns:
            plt.Figure: 生成的 matplotlib 图形对象。
        """
        df = self.summary.sort_values('total_sum', key=abs, ascending=False).copy()
        df['cumulative'] = df['total_sum'].cumsum()
        df['cumulative_pct'] = df['cumulative'] / df['total_sum'].sum() * 100

        fig, ax1 = plt.subplots(figsize=(self.fig_width, self.fig_height))
        colors = ['red' if x > 0 else 'green' for x in df['total_sum']]
        bars = ax1.bar(range(len(df)), df['total_sum'], color=colors, alpha=0.7)
        ax1.axhline(0, color='black', linewidth=1)
        ax1.set_ylabel('总贡献 (ΔR)')
        ax1.set_xlabel('单位排名')

        ax2 = ax1.twinx()
        ax2.plot(range(len(df)), df['cumulative_pct'], color='blue', marker='o', linewidth=2)
        ax2.set_ylabel('累积贡献率 (%)', color='blue')
        ax2.axhline(80, color='orange', linestyle='--', linewidth=2, alpha=0.7)
        ax2.text(len(df) * 0.7, 82, '80%线', color='orange', fontsize=11)

        # 标注前30个单位名称
        for i in range(min(30, len(df))):
            ax1.text(i, df.iloc[i]['total_sum'], df.iloc[i]['name'],
                     rotation=90, ha='center', va='bottom', fontsize=9)

        ax1.set_title('帕累托分析：识别关键影响单位')
        plt.tight_layout()
        self._save_figure(fig, '07_帕累托分析图', output_dir)
        return fig

    def create_dashboard(self, output_dir: str = 'charts_dashboard') -> None:
        """
        一键生成全部7张专业图表，构成可视化仪表盘。

        按顺序调用所有绘图方法，生成完整的分析报告图表集。

        Args:
            output_dir (str, optional): 输出目录。默认为 'charts_dashboard'。
        """
        self.logger.info("🚀 开始生成 LMDI 可视化仪表盘...")
        self.plot_total_rate_trend(output_dir)
        self.plot_waterfall(output_dir=output_dir)
        self.plot_top_centers_trend(output_dir=output_dir)
        self.plot_center_scatter_matrix(output_dir)
        self.plot_effect_decomposition(output_dir)
        self.plot_contribution_heatmap(output_dir=output_dir)
        self.plot_pareto_analysis(output_dir)
        self.logger.info(f"✅ 所有图表已保存至目录: {output_dir}/")