"""Base node class for ingestion pipeline."""

from abc import ABC, abstractmethod
from src.ingestion.models.data_contracts import Event, EventType
from loguru import logger


class BaseNode(ABC):
    """
    Abstract base class for all processing nodes in the ingestion pipeline.

    Each node follows the pattern:
    1. Receive an event
    2. Validate input event type
    3. Process the data
    4. Emit a new event

    All nodes must implement the process() method.
    """

    @abstractmethod
    def process(self, input_event: Event) -> Event:
        """
        Process an input event and return an output event.

        This is the main method that each node must implement.
        It should:
        1. Validate the input event type
        2. Extract payload data
        3. Perform node-specific processing
        4. Return a new event with the results

        Args:
            input_event: The event to process

        Returns:
            A new event with the processing results

        Raises:
            ValueError: If input event type is incorrect
            IngestionError: If processing fails
        """
        pass

    def validate_input(self, event: Event, expected_type: EventType) -> None:
        """
        Validate that the input event is of the expected type.

        Args:
            event: The event to validate
            expected_type: The expected event type

        Raises:
            ValueError: If event type doesn't match
        """
        if event.type != expected_type:
            error_msg = f"{self.__class__.__name__} expected event type {expected_type.value}, got {event.type.value}"
            logger.error(error_msg)
            raise ValueError(error_msg)

    def log_processing(self, node_name: str, input_type: EventType, output_type: EventType):
        """Log successful processing."""
        logger.info(f"{node_name}: {input_type.value} → {output_type.value}")
