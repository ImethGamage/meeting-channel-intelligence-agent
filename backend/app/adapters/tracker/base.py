from abc import ABC, abstractmethod
from typing import Dict, Any, List

class TrackerAdapter(ABC):
    @abstractmethod
    def create_item(self, extraction_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Creates a tracker item for the given extraction_id and payload.
        """
        pass

    @abstractmethod
    def list_items(self) -> List[Dict[str, Any]]:
        """
        Lists all created tracker items.
        """
        pass
