from enum import Enum


class UserRole(str, Enum):
    CANDIDATE = "CANDIDATE"
    ADMIN = "ADMIN"


class CareerLevel(str, Enum):
    INTERN = "INTERN"
    FRESHER = "FRESHER"
    JUNIOR = "JUNIOR"
    MIDDLE = "MIDDLE"
    SENIOR = "SENIOR"


class ScanType(str, Enum):
    QUICK_SCAN = "QUICK_SCAN"
    DEEP_SCAN = "DEEP_SCAN"


class AnalysisStatus(str, Enum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class RecommendationPriority(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
