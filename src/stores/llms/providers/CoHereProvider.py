from ..LLMInterface import LLMInterface
import cohere
from ..LLMEnums import CoHereEnums, DocumentTypeEnum
import logging


class CoHereProvider(LLMInterface):

    def __init__(
        self,
        api_key: str,
        default_input_max_characters: int = 1000,
        default_generation_max_output_tokens: int = 1000,
        default_generation_temperature: float = 0.1,
    ):
        self.api_key = api_key
        self.default_input_max_characters = default_input_max_characters
        self.default_generation_max_output_tokens = (
            default_generation_max_output_tokens
        )
        self.default_generation_temperature = default_generation_temperature

        self.generation_model_id = None
        self.embedding_model_id = None
        self.embedding_size = None

        self.client = cohere.Client(api_key=self.api_key)
        self.enums = CoHereEnums

        self.logger = logging.getLogger(__name__)

    def set_generation_model(self, model_id: str):
        self.generation_model_id = model_id

    def set_embedding_model(self, model_id: str, embedding_size: int = None):
        self.embedding_model_id = model_id
        self.embedding_size = embedding_size

    def process_text(self, text: str):
        return text[: self.default_input_max_characters].strip()

    def generate_text(
        self,
        prompt: str,
        chat_history: list = None,
        max_output: int = None,
        temperature: float = None,
    ):
        if not self.client:
            self.logger.error("CoHere client was not set")
            return None

        if not self.generation_model_id:
            self.logger.error("Generation model for CoHere was not set")
            return None

        max_output = (
            max_output
            if max_output is not None
            else self.default_generation_max_output_tokens
        )
        temperature = (
            temperature if temperature is not None else self.default_generation_temperature
        )

        preamble = None
        history = []
        for message in chat_history or []:
            role = message.get("role", CoHereEnums.USER.value)
            content = (
                message.get("message")
                or message.get("text")
                or message.get("content")
                or ""
            )
            if role == CoHereEnums.SYSTEM.value:
                preamble = content
            else:
                history.append({"role": role, "message": content})

        kwargs = {}
        if preamble:
            kwargs["preamble"] = preamble

        response = self.client.chat(
            model=self.generation_model_id,
            chat_history=history,
            message=prompt,
            temperature=temperature,
            max_tokens=max_output,
            **kwargs,
        )

        if not response or not response.text:
            self.logger.error("Error while generating text with CoHere")
            return None

        return response.text

    def embed_text(self, text: str, document_type: str = None):
        if not self.client:
            self.logger.error("CoHere client was not set")
            return None

        if not self.embedding_model_id:
            self.logger.error("Embedding model for CoHere was not set")
            return None

        input_type = CoHereEnums.DOCUMENT.value
        if document_type == DocumentTypeEnum.QUERY.value:
            input_type = CoHereEnums.QUERY.value

        response = self.client.embed(
            model=self.embedding_model_id,
            texts=[self.process_text(text)],
            input_type=input_type,
            embedding_types=["float"],
        )

        if not response or not response.embeddings:
            self.logger.error("Error while embedding text with CoHere")
            return None

        embeddings = response.embeddings
        if isinstance(embeddings, list):
            vectors = embeddings
        else:
            vectors = getattr(embeddings, "float_", None) or getattr(
                embeddings, "float", None
            )

        if not vectors:
            self.logger.error("Error while embedding text with CoHere")
            return None

        return vectors[0]

    def construct_prompt(self, prompt: str, role: str):
        role_value = role.value if hasattr(role, "value") else role
        return {
            "role": role_value,
            "message": self.process_text(prompt),
        }
