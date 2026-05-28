"""Data models for CDE patent data."""

from dataclasses import dataclass, field, asdict
from typing import Optional


@dataclass
class PatentRecord:
    """A single patent record from the list."""

    smidCode: str = ""
    slh: str = ""
    ypmc: str = ""
    yplx: str = ""
    zclx: str = ""
    qymc: str = ""
    cbrq: str = ""
    cyrqymc: str = ""
    cyrpzwh: str = ""
    gksj: str = ""

    # Detail fields (filled after detail fetch)
    jx: str = ""
    gg: str = ""
    lxr: str = ""
    lxdh: str = ""
    txdz: str = ""
    dzyx: str = ""

    detail_fetched: bool = False

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_api_record(cls, data: dict) -> "PatentRecord":
        """Create a PatentRecord from an API list response record."""
        return cls(
            smidCode=data.get("smidCode", ""),
            slh=data.get("slh", ""),
            ypmc=data.get("ypmc", ""),
            yplx=data.get("yplx", ""),
            zclx=data.get("zclx", ""),
            qymc=data.get("qymc", ""),
            cbrq=data.get("cbrq", ""),
            cyrqymc=data.get("cyrqymc", ""),
            cyrpzwh=data.get("cyrpzwh", ""),
            gksj=data.get("gksj", ""),
        )

    def merge_detail(self, detail_data: dict) -> list["PatentDeclaration"]:
        """Merge detail API data into this record and return patent declarations."""
        self.jx = detail_data.get("jx", "")
        self.gg = detail_data.get("gg", "")
        self.lxr = detail_data.get("lxr", "")
        self.lxdh = detail_data.get("lxdh", "")
        self.txdz = detail_data.get("txdz", "")
        self.dzyx = detail_data.get("dzyx", "")
        self.detail_fetched = True

        declarations = []
        for item in detail_data.get("zldjSmgxList", []):
            declarations.append(
                PatentDeclaration(
                    smidCode=self.smidCode,
                    djdzlh=item.get("djdzlh", ""),
                    qlyqxbh=item.get("qlyqxbh", ""),
                    zlsmlx=item.get("zlsmlx", ""),
                    bz=item.get("bz", ""),
                )
            )
        return declarations


@dataclass
class PatentDeclaration:
    """A patent declaration sub-record."""

    smidCode: str = ""
    djdzlh: str = ""
    qlyqxbh: str = ""
    zlsmlx: str = ""
    bz: str = ""

    def to_dict(self) -> dict:
        return asdict(self)
