import pandas as pd

from dataclasses import dataclass, field
from datetime import date

@dataclass
class LmdiData():
    """标准数据类, 存储LMDI模型需要的数据"""
    
    type_: str   
    date_: date  
    data: pd.DataFrame = field(default_factory = pd.DataFrame)