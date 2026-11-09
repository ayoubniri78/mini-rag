from .BaseController import BaseController
from models.db_schemes import Project
from stores.llms.LLMEnums import DocumentTypeEnum
from typing import List
from stores.llms.template.template_parser import TemplateParser
from models.db_schemes import DataChunk
import json


class NlpController(BaseController):
    def __init__(self, vectordb_client, generation_client, embedding_client,template_parser:TemplateParser):
        super().__init__()

        self.vectordb_client = vectordb_client
        self.generation_client = generation_client
        self.embedding_client = embedding_client
        self.template_parser=template_parser

    def create_collection_name(self, project_id) -> str:
        return f"collection_{project_id}".strip()

    def reset_vector_db_collection(self, project: Project):
        collection_name = self.create_collection_name(project.project_id)
        return self.vectordb_client.delete_collection(collection_name)

    def get_vector_db_collection_info(self, project: Project):
        collection_name = self.create_collection_name(project_id=project.project_id)
        if not self.vectordb_client.is_collection_existed(collection_name):
            return {}

        collection_info = self.vectordb_client.get_collection_info(
            collection_name=collection_name
        )

        if hasattr(collection_info, "model_dump"):
            return collection_info.model_dump(mode="json")
        if hasattr(collection_info, "dict"):
            return collection_info.dict()
        return json.loads(json.dumps(collection_info, default=lambda x: x.__dict__))

    def index_into_vector_db(
    self,
    project: Project,
    chunks: List[DataChunk],
    chunks_ids: List[int],
    do_reset: bool = False,
    ):

        collection_name = self.create_collection_name(project.project_id)

        texts = [c.chunk_text for c in chunks]
        metadata = [c.chunk_metadata for c in chunks]
        vectors = []

        for text in texts:
            vectors.append(
                self.embedding_client.embed_text(
                    text=text,
                    document_type=DocumentTypeEnum.DOCUMENT.value,
                )
            )

        if any(not vector for vector in vectors):
            return False

        # Create or reset collection
        self.vectordb_client.create_collection(
            collection_name=collection_name,
            embedding_size=self.embedding_client.embedding_size,
            do_reset=do_reset,
        )

        # Insert points
        is_inserted = self.vectordb_client.insert_many(
            collection_name=collection_name,
            texts=texts,
            metadata=metadata,
            vectors=vectors,
            record_ids=chunks_ids,
        )

        return is_inserted

    def search_vector_db_collection(self, project: Project, text: str, limit: int = 10):
            # step 1: get collection name
            collection_name = self.create_collection_name(project_id=project.project_id)

            # step 2: get text embedding vector
            vector = self.embedding_client.embed_text(
                text=text,
                document_type=DocumentTypeEnum.QUERY.value,
            )

            if not vector or len(vector) == 0:
                return False

            # step 3: do semantic search
            results = self.vectordb_client.search_by_vector(
                collection_name=collection_name,
                vector=vector,
                limit=limit,
            )

            return results

    def answer_rag_question(self, project: Project, query: str, limit: int = 10, language: str = None):
            # step 1: get collection name
            retrieved_documents = self.search_vector_db_collection(
                text=query,
                limit=limit,
                project=project,
            )

            if not retrieved_documents or len(retrieved_documents) == 0:
                return None

            # step 2: construct llm prompt
            self.template_parser.set_lang(language=language)

            system_prompt = self.template_parser.get("rag", "system_prompt")

            documents_prompt = "\n".join([
                self.template_parser.get(
                    "rag",
                    "documents_prompt",
                    {
                        "doc_num": idx + 1,
                        "chunk_text": doc.text,
                    },
                )
                for idx, doc in enumerate(retrieved_documents)
            ])

            footer_prompt = self.template_parser.get("rag", "footer_prompt")

            chat_history = [
                self.generation_client.construct_prompt(
                    prompt=system_prompt,
                    role=self.generation_client.enums.SYSTEM.value,
                )
            ]
            full_prompt = "\n\n".join([documents_prompt, footer_prompt])

            answer = self.generation_client.generate_text(
                prompt=full_prompt,
                chat_history=chat_history,
            )
            return answer, full_prompt, chat_history