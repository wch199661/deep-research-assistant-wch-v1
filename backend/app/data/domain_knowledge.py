DOMAIN_KEYWORDS = {
    "radar": [
        "雷达", "radar", "相控阵", "波束形成", "STAP", "CFAR", "SAR", "ISAR", "脉冲压缩",
    ],
    "communication": [
        "通信", "communication", "wireless", "5G", "6G", "MIMO", "OFDM", "LDPC", "Polar", "链路预算",
    ],
    "navigation": [
        "导航", "navigation", "GNSS", "GPS", "北斗", "Galileo", "RTK", "PPP", "电离层",
    ],
    "chip": [
        "芯片", "chip", "ic", "ASIC", "FPGA", "SoC", "Verilog", "VHDL", "时序收敛", "UVM",
    ],
}

SYNONYMS = {
    "卫星导航": ["GNSS", "GPS", "北斗", "BDS"],
    "massive mimo": ["大规模MIMO", "Massive MIMO", "多天线"],
    "ofdm": ["正交频分复用", "OFDM"],
    "相控阵": ["phased array", "phased-array", "电子扫描阵列"],
    "芯片设计": ["IC design", "VLSI", "EDA"],
}

FOLLOW_UP_TEMPLATES = {
    "radar": [
        "这类方法在低SNR条件下的鲁棒性如何？",
        "是否有公开代码或可复现实验？",
        "与STAP相比该方法复杂度差异多大？",
    ],
    "communication": [
        "该方案在频谱效率与能耗上如何权衡？",
        "是否满足3GPP近期版本的关键指标？",
        "在高移动场景下性能是否退化？",
    ],
    "navigation": [
        "是否比较了GPS/BDS/Galileo多系统融合效果？",
        "误差源建模是否覆盖电离层与多路径？",
        "RTK/PPP收敛时间的量化结果是什么？",
    ],
    "chip": [
        "时序收敛与面积/功耗的权衡如何？",
        "验证覆盖率是否达到了可投片标准？",
        "是否有工艺节点迁移的可行性分析？",
    ],
    "general": [
        "是否有近三年的系统综述可对照？",
        "结论依赖的关键假设有哪些？",
        "哪些实验设置最影响结果可信度？",
    ],
}

SUGGESTION_SEEDS = [
    "2020-2024 相控阵雷达波束形成算法综述",
    "Massive MIMO 在 5G 系统中的关键挑战",
    "北斗与GPS融合定位的PPP算法比较",
    "低功耗 SoC 的时钟门控与电源门控策略",
    "STAP 在机载雷达杂波抑制中的复杂度优化",
    "6G 太赫兹通信链路预算模型",
]
