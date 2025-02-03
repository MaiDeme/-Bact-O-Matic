class AnnotationState:
    NOT_ANNOTATED = 0
    IN_WORK = 1
    PENDING = 2
    VALIDATED = 3
    REJECTED = 4
    ABANDONED = 5

    choices = [
        (NOT_ANNOTATED, "Not annotated"),
        (VALIDATED, "Validated"),
        (IN_WORK, "In Work"),
        (PENDING, "Pending"),
        (REJECTED, "Rejected"),
        (ABANDONED, "Abandoned"),
    ]