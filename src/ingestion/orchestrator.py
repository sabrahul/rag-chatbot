"""Event-driven ingestion orchestrator."""

from queue import Queue
from typing import Dict, List
from datetime import datetime
from loguru import logger

from src.ingestion.models.data_contracts import (
    Event,
    EventType,
    IngestionResult,
    IngestionError
)
from src.ingestion.nodes.base import BaseNode


class IngestionOrchestrator:
    """
    Event-driven workflow coordinator for document ingestion.

    Routes events through processing nodes in sequence:
    DOCUMENT_RECEIVED → TEXT_EXTRACTED → TEXT_CLEANED → CHUNKS_CREATED →
    EMBEDDINGS_CREATED → INGESTION_COMPLETED

    Features:
    - Linear workflow execution
    - Event logging for debugging
    - Error handling with detailed reporting
    - Resumable workflows (via workflow_state table)
    """

    def __init__(self):
        """Initialize orchestrator."""
        self.event_queue: Queue[Event] = Queue()
        self.handlers: Dict[EventType, BaseNode] = {}
        self.event_log: List[Event] = []
        logger.info("IngestionOrchestrator initialized")

    def register_node(self, event_type: EventType, node: BaseNode) -> None:
        """
        Register a processing node to handle a specific event type.

        Args:
            event_type: The event type this node consumes
            node: The node instance that will process the event
        """
        self.handlers[event_type] = node
        logger.debug(f"Registered {node.__class__.__name__} for {event_type.value}")

    def start_ingestion(self, file_path: str, user_id: str) -> IngestionResult:
        """
        Start document ingestion workflow.

        This is the main entry point that triggers the DOCUMENT_RECEIVED event.

        Args:
            file_path: Path to the document file
            user_id: User who uploaded the document

        Returns:
            IngestionResult with success status and document_id

        Raises:
            IngestionError: If workflow fails
        """
        logger.info(f"Starting ingestion for file: {file_path}, user: {user_id}")
        start_time = datetime.now()

        # Create initial event
        initial_event = Event(
            type=EventType.DOCUMENT_RECEIVED,
            payload={
                "file_path": file_path,
                "user_id": user_id
            },
            metadata={"start_time": start_time.isoformat()}
        )

        # Add to queue and process
        self.event_queue.put(initial_event)
        result = self._process_workflow()

        # Add processing time
        if result.success:
            processing_time = (datetime.now() - start_time).total_seconds()
            result.processing_time = processing_time
            logger.success(
                f"Ingestion completed for document {result.document_id} in {processing_time:.2f}s"
            )
        else:
            logger.error(f"Ingestion failed: {result.error}")

        return result

    def _process_workflow(self) -> IngestionResult:
        """
        Process events in the queue until completion or error.

        Returns:
            IngestionResult indicating success or failure
        """
        while not self.event_queue.empty():
            event = self.event_queue.get()
            self.event_log.append(event)

            logger.debug(f"Processing event: {event.type.value}")

            # Check for completion
            if event.type == EventType.INGESTION_COMPLETED:
                return IngestionResult(
                    success=True,
                    document_id=event.payload.get("document_id"),
                    chunks_created=event.payload.get("chunks_created", 0),
                    entities_extracted=event.payload.get("entities_extracted", 0)
                )

            # Check for failure
            if event.type == EventType.INGESTION_FAILED:
                return IngestionResult(
                    success=False,
                    error=event.payload.get("error", "Unknown error")
                )

            # Get handler for this event type
            handler = self.handlers.get(event.type)
            if not handler:
                error_msg = f"No handler registered for event type: {event.type.value}"
                logger.error(error_msg)
                return IngestionResult(success=False, error=error_msg)

            # Process event
            try:
                output_event = handler.process(event)
                self.event_queue.put(output_event)
                logger.debug(f"Event processed: {event.type.value} → {output_event.type.value}")

            except Exception as e:
                return self._handle_error(event, e)

        # If queue is empty without reaching completion, something went wrong
        return IngestionResult(
            success=False,
            error="Workflow incomplete - no completion event received"
        )

    def _handle_error(self, failed_event: Event, exception: Exception) -> IngestionResult:
        """
        Handle processing error.

        Args:
            failed_event: The event that failed
            exception: The exception that was raised

        Returns:
            IngestionResult with error details
        """
        error_msg = f"Error processing {failed_event.type.value}: {str(exception)}"
        logger.exception(error_msg)

        # Create failure event
        failure_event = Event(
            type=EventType.INGESTION_FAILED,
            payload={
                "error": error_msg,
                "failed_event_type": failed_event.type.value,
                "exception_type": exception.__class__.__name__
            }
        )
        self.event_log.append(failure_event)

        return IngestionResult(
            success=False,
            error=error_msg
        )

    def get_event_log(self) -> List[Event]:
        """Get the full event log for debugging."""
        return self.event_log

    def clear_event_log(self) -> None:
        """Clear the event log."""
        self.event_log.clear()
        logger.debug("Event log cleared")
