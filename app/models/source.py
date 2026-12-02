from enum import Enum


class Resource(Enum):
    BDO = "bdo"
    DWDS = "dwds"
    AWB = "awb"


class Source(Enum):
    BWB = "bwb"
    DIBS = "dibs"
    WBF = "wbf"
    DWDS = "dwds"
    AWB = "awb"


BDO_SOURCES = [Source.BWB, Source.DIBS, Source.WBF]
