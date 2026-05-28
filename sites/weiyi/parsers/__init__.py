"""微医 (wedic.guahao.com) parsers."""

from sites.weiyi.parsers.disease_parser import WeiyiDiseaseParser
from sites.weiyi.parsers.drug_parser import WeiyiDrugParser
from sites.weiyi.parsers.doctor_parser import WeiyiDoctorParser

__all__ = [
    "WeiyiDiseaseParser",
    "WeiyiDrugParser",
    "WeiyiDoctorParser",
]
