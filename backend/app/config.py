from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

# pydantic-settings below only populates the fields this class declares.
# Cognee reads its own config (LLM_PROVIDER, LLM_MODEL, EMBEDDING_*, etc.)
# straight from os.environ, so .env has to actually be loaded into the
# process environment too, not just parsed into this Settings object.
load_dotenv()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", populate_by_name=True
    )

    # Qwen on Alibaba Cloud (DashScope / Model Studio, OpenAI-compatible endpoint)
    dashscope_api_key: str = Field(default="", alias="DASHSCOPE_API_KEY")
    dashscope_base_url: str = Field(
        default="https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
        alias="DASHSCOPE_BASE_URL",
    )
    dashscope_region: str = Field(default="ap-southeast-1", alias="DASHSCOPE_REGION")
    qwen_model: str = Field(default="qwen-plus", alias="QWEN_MODEL")
    qwen_fast_model: str = Field(default="qwen-turbo", alias="QWEN_FAST_MODEL")

    # Cognee memory layer
    use_cognee: bool = Field(default=True, alias="USE_COGNEE")
    cognee_dataset: str = Field(default="mnemo", alias="COGNEE_DATASET")
    cognify_every: int = Field(default=4, alias="COGNIFY_EVERY")

    # Context-budgeted recall: how many memories the agent is allowed to load
    # into its working context per turn (the "limited context window").
    context_budget: int = Field(default=6, alias="CONTEXT_BUDGET")

    # Server
    host: str = Field(default="0.0.0.0", alias="HOST")
    port: int = Field(default=8000, alias="PORT")

    @property
    def qwen_enabled(self) -> bool:
        return bool(self.dashscope_api_key)


settings = Settings()
