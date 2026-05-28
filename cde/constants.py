"""Constants for the CDE patent crawler."""

BASE_URL = "https://zldj.cde.org.cn"
LIST_URL = f"{BASE_URL}/list?listType=PatentStatementList"
LIST_API = "/api/zlsm/getList"
DETAIL_API = "/api/zlsm/getInfo"

PAGE_SIZE = 10

# Column mapping: API field -> display name
LIST_FIELDS = {
    "smidCode": "记录ID",
    "slh": "受理号",
    "ypmc": "药品名称",
    "yplx": "药品类型",
    "zclx": "注册分类",
    "qymc": "申请人名称",
    "cbrq": "受理日期",
    "cyrqymc": "持证商名称",
    "cyrpzwh": "批准文号/注册证号",
    "gksj": "公开时间",
}

DETAIL_FIELDS = {
    "jx": "剂型",
    "gg": "规格",
    "lxr": "联系人",
    "lxdh": "联系电话",
    "txdz": "通讯地址",
    "dzyx": "电子邮箱",
}

PATENT_FIELDS = {
    "djdzlh": "登记的专利号",
    "qlyqxbh": "登记的权利要求项编号",
    "zlsmlx": "专利声明类型",
    "bz": "备注",
}

LIST_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS patent_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    smidCode TEXT NOT NULL UNIQUE,
    slh TEXT DEFAULT '',
    ypmc TEXT DEFAULT '',
    yplx TEXT DEFAULT '',
    zclx TEXT DEFAULT '',
    qymc TEXT DEFAULT '',
    cbrq TEXT DEFAULT '',
    cyrqymc TEXT DEFAULT '',
    cyrpzwh TEXT DEFAULT '',
    gksj TEXT DEFAULT '',
    jx TEXT DEFAULT '',
    gg TEXT DEFAULT '',
    lxr TEXT DEFAULT '',
    lxdh TEXT DEFAULT '',
    txdz TEXT DEFAULT '',
    dzyx TEXT DEFAULT '',
    detail_fetched INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
"""

PATENT_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS patent_declarations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    smidCode TEXT NOT NULL,
    djdzlh TEXT DEFAULT '',
    qlyqxbh TEXT DEFAULT '',
    zlsmlx TEXT DEFAULT '',
    bz TEXT DEFAULT '',
    FOREIGN KEY (smidCode) REFERENCES patent_records(smidCode)
)
"""

CHECKPOINT_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS crawler_checkpoint (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    current_page INTEGER DEFAULT 1,
    total_pages INTEGER DEFAULT 0,
    total_records INTEGER DEFAULT 0,
    records_with_detail INTEGER DEFAULT 0,
    status TEXT DEFAULT 'running',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
"""

CREATE_TABLES_SQL = [LIST_TABLE_SQL, PATENT_TABLE_SQL, CHECKPOINT_TABLE_SQL]

INDEX_SQLS = [
    "CREATE INDEX IF NOT EXISTS idx_patent_records_smid ON patent_records(smidCode)",
    "CREATE INDEX IF NOT EXISTS idx_patent_declarations_smid ON patent_declarations(smidCode)",
    "CREATE INDEX IF NOT EXISTS idx_patent_records_detail ON patent_records(detail_fetched)",
]
