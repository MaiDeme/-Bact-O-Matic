class AnnotationState:
    NOT_ANNOTATED = 0
    IN_WORK = 1
    PENDING = 2
    VALIDATED = 3
    REJECTED = 4
    ABANDONED = 5
    EMPTY = 6
    DEFERRED = 7

    choices = [
        (NOT_ANNOTATED, "Not annotated"), # Assign to someone but untouch yet
        (VALIDATED, "Validated"), # Done
        (IN_WORK, "In Work"), # Someone is working on it and has at least a comment
        (PENDING, "Pending"), # Waiting to be validated
        (REJECTED, "Rejected"), 
        (ABANDONED, "Abandoned"), # Annotator has abandoned the annotation
        (EMPTY, "Empty"), #Just a placeholder
        (DEFERRED, "Deferred") # Annotation is paused (e.g. waiting for more data)
    ]