# Resume Parse Service
# 简历解析服务 — MinerU v4 API + DeepSeek LLM 结构化提取

import json
import logging
import os
import re
import time
import zipfile
from dataclasses import dataclass
from io import BytesIO
from typing import Any, Callable, Dict, List, Optional, Tuple

import httpx

from app.services.ai_client import AIClient
from app.services.resume_optimize_service import _normalize_resume_data

logger = logging.getLogger(__name__)


# ============== Data Classes ==============


@dataclass
class MinerUResult:
    """Result from MinerU v4 extraction."""

    markdown: str
    content_list: List[Dict[str, Any]]
    discarded_texts: List[str]


# ============== MinerU API Client ==============


class MinerUClient:
    """Sync client for MinerU v4 Precision Extract API."""

    def __init__(
        self,
        token: str,
        base_url: str,
        model_version: str,
        max_poll_iterations: int,
        poll_interval: float,
        timeout: float,
    ):
        self.token = token
        self.base_url = base_url.rstrip("/")
        self.model_version = model_version
        self.max_poll_iterations = max_poll_iterations
        self.poll_interval = poll_interval
        self.timeout = timeout
        self._client = httpx.Client(
            timeout=httpx.Timeout(timeout),
            verify=True,
        )
        self._client.headers.update({"Authorization": f"Bearer {token}"})

    def __del__(self):
        try:
            self._client.close()
        except Exception:
            pass

    def extract(self, file_path: str, filename: str) -> MinerUResult:
        """Full MinerU v4 API pipeline: upload -> poll -> download -> parse."""
        if not self.token:
            raise ValueError("MINERU_TOKEN not configured")

        # Step 1: Request upload URL
        batch_id, upload_url = self._request_upload_url(filename)

        # Step 2: Upload file to OSS
        with open(file_path, "rb") as f:
            file_data = f.read()
        self._upload_file(upload_url, file_data)

        # Step 3: Poll for result
        zip_url = self._poll_result(batch_id)

        # Step 4: Download ZIP and parse
        return self._download_and_parse(zip_url)

    def _request_upload_url(self, filename: str) -> Tuple[str, str]:
        """POST to /file-urls/batch to get batch_id and upload_url."""
        url = f"{self.base_url}/file-urls/batch"
        payload = {
            "files": [{"name": filename}],
            "model_version": self.model_version,
        }
        try:
            response = self._client.post(url, json=payload)
            response.raise_for_status()
            result = response.json()
        except httpx.HTTPStatusError as exc:
            logger.error("MinerU batch request failed | status=%s | url=%s", exc.response.status_code, url)
            raise
        except httpx.TimeoutException:
            logger.error("MinerU batch request timeout | url=%s", url)
            raise
        except Exception as exc:
            logger.error("MinerU batch request error | exc_type=%s | url=%s", type(exc).__name__, url)
            raise

        if result.get("code") != 0:
            msg = result.get("message", "unknown error")
            logger.error("MinerU batch request returned error | code=%s | message=%s", result.get("code"), msg)
            raise RuntimeError(f"MinerU batch request failed: {msg}")

        data = result.get("data", {})
        batch_id = data.get("batch_id")
        file_urls = data.get("file_urls", [])
        upload_url = file_urls[0] if file_urls else None

        if not batch_id or not upload_url:
            logger.error("MinerU batch response missing batch_id or upload_url | data=%s", data)
            raise RuntimeError("MinerU batch response missing required fields")

        logger.info("MinerU batch created | batch_id=%s", batch_id)
        return batch_id, upload_url

    def _upload_file(self, upload_url: str, file_data: bytes) -> None:
        """PUT file binary data to OSS upload URL."""
        try:
            with httpx.Client(verify=True) as upload_client:
                response = upload_client.put(upload_url, content=file_data)
                response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            logger.error("MinerU file upload failed | status=%s | url=%s", exc.response.status_code, upload_url)
            raise
        except httpx.TimeoutException:
            logger.error("MinerU file upload timeout | url=%s", upload_url)
            raise
        except Exception as exc:
            logger.error("MinerU file upload error | exc_type=%s | url=%s", type(exc).__name__, upload_url)
            raise

        logger.info("MinerU file uploaded | size=%d bytes", len(file_data))

    def _poll_result(self, batch_id: str) -> str:
        """Poll /extract-results/batch/{batch_id} until done or max iterations reached."""
        url = f"{self.base_url}/extract-results/batch/{batch_id}"

        for iteration in range(self.max_poll_iterations):
            time.sleep(self.poll_interval)

            try:
                response = self._client.get(url)
                response.raise_for_status()
                data = response.json().get("data", {})
            except httpx.HTTPStatusError as exc:
                logger.error("MinerU poll failed | status=%s | batch_id=%s", exc.response.status_code, batch_id)
                raise
            except httpx.TimeoutException:
                logger.error("MinerU poll timeout | batch_id=%s", batch_id)
                raise
            except Exception as exc:
                logger.error("MinerU poll error | exc_type=%s | batch_id=%s", type(exc).__name__, batch_id)
                raise

            extract_result = data.get("extract_result", [{}])[0]
            state = extract_result.get("state")
            logger.debug("MinerU poll | iteration=%d | batch_id=%s | state=%s", iteration + 1, batch_id, state)

            if state == "done":
                zip_url = extract_result.get("full_zip_url")
                if not zip_url:
                    logger.error("MinerU done but no zip_url | batch_id=%s", batch_id)
                    raise RuntimeError("MinerU extraction done but zip URL missing")
                logger.info("MinerU extraction complete | batch_id=%s", batch_id)
                return zip_url

            if state == "failed":
                err_msg = extract_result.get("err_msg", "unknown error")
                logger.error("MinerU extraction failed | batch_id=%s | err=%s", batch_id, err_msg)
                raise RuntimeError(f"MinerU extraction failed: {err_msg}")

        logger.error("MinerU poll exceeded max iterations | batch_id=%s | max=%d", batch_id, self.max_poll_iterations)
        raise RuntimeError(f"MinerU extraction poll timeout after {self.max_poll_iterations} iterations")

    def _download_and_parse(self, zip_url: str) -> MinerUResult:
        """Download ZIP, extract full.md and content_list.json."""
        try:
            response = self._client.get(zip_url)
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            logger.error("MinerU ZIP download failed | status=%s | url=%s", exc.response.status_code, zip_url)
            raise
        except httpx.TimeoutException:
            logger.error("MinerU ZIP download timeout | url=%s", zip_url)
            raise
        except Exception as exc:
            logger.error("MinerU ZIP download error | exc_type=%s | url=%s", type(exc).__name__, zip_url)
            raise

        try:
            z = zipfile.ZipFile(BytesIO(response.content))
        except zipfile.BadZipFile as exc:
            logger.error("MinerU downloaded file is not a valid ZIP | url=%s", zip_url)
            raise RuntimeError("MinerU response is not a valid ZIP file") from exc

        # Extract markdown
        markdown = ""
        if "full.md" in z.namelist():
            markdown_raw = z.read("full.md")
            markdown = markdown_raw.decode("utf-8") if markdown_raw else ""

        # Extract content_list (find by matching "content_list" in filename)
        content_list: List[Dict[str, Any]] = []
        for name in z.namelist():
            if "content_list" in name.lower():
                try:
                    content_list = json.loads(z.read(name))
                except (json.JSONDecodeError, KeyError) as exc:
                    logger.warning("Failed to parse content_list from ZIP | name=%s | exc=%s", name, exc)
                break

        # Filter discarded texts
        discarded_texts = self._filter_discarded(content_list)

        logger.info(
            "MinerU result parsed | markdown_chars=%d | content_blocks=%d | discarded=%d",
            len(markdown),
            len(content_list),
            len(discarded_texts),
        )
        return MinerUResult(markdown=markdown, content_list=content_list, discarded_texts=discarded_texts)

    @staticmethod
    def _filter_discarded(content_list: List[Dict[str, Any]]) -> List[str]:
        """Filter discarded blocks — exclude empty text and pure noise, keep meaningful content."""
        texts: List[str] = []
        for block in content_list:
            if block.get("type") != "discarded":
                continue
            text = str(block.get("text", "")).strip()
            if not text:
                continue
            # Exclude pure numeric noise like "000 "
            if re.fullmatch(r"[\d\s]+", text):
                continue
            texts.append(text)
        return texts


# ============== LLM Structured Parser ==============


class LLMStructuredParser:
    """Parse resume structure using DeepSeek LLM via AIClient."""

    def __init__(self, ai_client: AIClient):
        self.ai_client = ai_client

    def parse_resume(
        self, markdown: str, discarded_texts: List[str], category: Optional[str] = None
    ) -> Dict[str, Any]:
        """Build LLM prompt and parse structured resume data from response.

        Raises on JSON parse failure or AI client failure — caller (Pipeline) handles degradation.
        """
        messages = self._build_prompt(markdown, discarded_texts, category)

        try:
            response_text = self.ai_client.chat_sync_httpx(
                messages,
                response_format={"type": "json_object"},
            )
            parsed = self._extract_json_from_response(response_text)
            if parsed is None:
                raise ValueError("Failed to parse JSON from LLM response")
            return parsed
        except Exception as first_exc:
            logger.warning(
                "LLM parse failed on first attempt, retrying with lower temperature | exc_type=%s",
                type(first_exc).__name__,
            )
            try:
                response_text = self.ai_client.chat_sync_httpx(
                    messages,
                    temperature=0.1,
                    response_format={"type": "json_object"},
                )
                parsed = self._extract_json_from_response(response_text)
                if parsed is None:
                    raise ValueError("Failed to parse JSON from LLM response on retry")
                return parsed
            except Exception as second_exc:
                logger.error(
                    "LLM parse failed after retry | exc_type=%s | second_exc=%s",
                    type(first_exc).__name__,
                    type(second_exc).__name__,
                )
                raise RuntimeError(f"LLM resume parsing failed: {second_exc}") from second_exc

    def _build_prompt(
        self, markdown: str, discarded_texts: List[str], category: Optional[str] = None
    ) -> List[Dict[str, str]]:
        """Build chat messages for resume structured extraction."""
        system_content = "你是一个专业的简历结构化解析助手"

        user_parts: List[str] = []
        user_parts.append("请解析以下简历内容，输出严格的 JSON 格式。")

        if category:
            user_parts.append(f"该用户属于{category}方向。")

        user_parts.append("\n--- 简历正文 ---\n")
        user_parts.append(markdown)

        if discarded_texts:
            user_parts.append("\n--- 补充信息（可能被遗漏的内容）---\n")
            user_parts.append("\n".join(f"- {t}" for t in discarded_texts))

        user_parts.append(
            '\n请输出以下字段的 json 数据，字段名使用 camelCase：\n'
            '- name: 姓名\n'
            '- email: 邮箱\n'
            '- phone: 电话\n'
            '- location: 所在地\n'
            '- summary: 个人简介/自我评价\n'
            '- skills: 技能列表（字符串数组）\n'
            '- workExperience: 工作经历（数组，每项包含 company, position, startDate, endDate, description）\n'
            '- education: 教育经历（数组，每项包含 school, major, degree, startDate, endDate）\n'
            '- projects: 项目经历（数组，每项包含 name, role, startDate, endDate, description, techStack）\n'
            '- certifications: 证书列表（字符串数组）\n'
            '- languages: 语言能力列表（字符串数组）\n'
            '- links: 链接字典（如 LinkedIn, GitHub 等，键值均为字符串）\n'
            '\n示例输出格式：\n'
            '{\n'
            '  "name": "张三",\n'
            '  "email": "zhangsan@example.com",\n'
            '  "workExperience": [\n'
            '    {\n'
            '      "company": "示例公司",\n'
            '      "position": "软件工程师",\n'
            '      "startDate": "2020-01",\n'
            '      "endDate": "2023-06",\n'
            '      "description": "负责后端开发"\n'
            '    }\n'
            '  ],\n'
            '  "education": [\n'
            '    {\n'
            '      "school": "示例大学",\n'
            '      "major": "计算机科学",\n'
            '      "degree": "本科",\n'
            '      "startDate": "2016-09",\n'
            '      "endDate": "2020-06"\n'
            '    }\n'
            '  ]\n'
            '}\n'
        )

        return [
            {"role": "system", "content": system_content},
            {"role": "user", "content": "\n".join(user_parts)},
        ]

    @staticmethod
    def _extract_json_from_response(text: str) -> Optional[Dict[str, Any]]:
        """Extract JSON dict from LLM response, handling markdown code block wrapping."""
        if not isinstance(text, str) or not text.strip():
            return None

        stripped = text.strip()

        # Try direct JSON parse first
        try:
            parsed = json.loads(stripped)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

        # Try extracting from markdown code block
        match = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", stripped, re.DOTALL)
        if match:
            try:
                parsed = json.loads(match.group(1).strip())
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                pass

        return None


# ============== Resume Parse Pipeline ==============


class ResumeParsePipeline:
    """Orchestrates MinerU extraction + LLM parsing with full fallback chain."""

    def __init__(
        self,
        mineru_client: MinerUClient,
        llm_parser: LLMStructuredParser,
    ):
        self.mineru_client = mineru_client
        self.llm_parser = llm_parser

    @staticmethod
    def _should_use_mineru(file_type: str) -> bool:
        """Determine if file type should use MinerU API."""
        return file_type.lower() in {"pdf", "png", "jpg", "jpeg"}

    def _notify_progress(
        self,
        progress_callback: Optional[Callable[[int, str], None]],
        progress: int,
        message: str,
    ) -> None:
        """Safely invoke progress callback, swallowing any exceptions."""
        if progress_callback is None:
            return
        try:
            progress_callback(progress, message)
        except Exception as exc:
            logger.warning("Progress callback failed | progress=%s | exc_type=%s", progress, type(exc).__name__)

    def parse(
        self,
        file_path: str,
        filename: str,
        file_type: str,
        category: Optional[str] = None,
        progress_callback: Optional[Callable[[int, str], None]] = None,
    ) -> Tuple[Dict[str, Any], str]:
        """Parse resume with full fallback chain.

        Returns:
            (parsed_data, raw_content) where parsed_data has camelCase keys.
        """
        parsed_data: Dict[str, Any] = {}
        raw_content: str = ""
        from_llm = False

        # Lazy imports to avoid circular dependency (resume_service imports resume_parse_service)
        from app.services.resume_service import _extract_text_from_file as _local_extract
        from app.services.resume_service import _parse_resume_structure as _local_parse

        if self._should_use_mineru(file_type):
            # ===== MinerU path (PDF / image) =====
            self._notify_progress(progress_callback, 10, "正在上传文件到文档解析服务...")

            mineru_result: Optional[MinerUResult] = None
            try:
                mineru_result = self.mineru_client.extract(file_path, filename)
            except Exception as exc:
                logger.warning(
                    "MinerU extraction failed, falling back to local extraction | exc_type=%s | file=%s",
                    type(exc).__name__,
                    file_path,
                )

            self._notify_progress(progress_callback, 30, "文档解析完成，正在进行智能提取...")

            if mineru_result is not None:
                # MinerU succeeded — use markdown + discarded_texts
                raw_content = mineru_result.markdown
                input_for_llm = mineru_result.markdown
            else:
                # MinerU failed — fallback to local extraction
                try:
                    raw_content = _local_extract(file_path, file_type)
                except Exception as exc:
                    logger.error(
                        "Local extraction also failed after MinerU failure | exc_type=%s | file=%s",
                        type(exc).__name__,
                        file_path,
                    )
                    raise
                input_for_llm = raw_content

            # Try LLM parsing
            self._notify_progress(progress_callback, 50, "正在使用AI分析简历结构...")
            discarded = mineru_result.discarded_texts if mineru_result is not None else []
            try:
                parsed_data = self.llm_parser.parse_resume(input_for_llm, discarded, category=category)
                from_llm = True
            except Exception as exc:
                logger.warning(
                    "LLM parsing failed, falling back to regex parser | exc_type=%s | file=%s",
                    type(exc).__name__,
                    file_path,
                )
                parsed_data = _local_parse(raw_content, category=category)
                from_llm = False

        else:
            # ===== Current extraction path (docx / doc / txt) =====
            self._notify_progress(progress_callback, 10, "正在读取文件...")

            try:
                raw_content = _local_extract(file_path, file_type)
            except Exception as exc:
                logger.error("Local extraction failed | exc_type=%s | file=%s", type(exc).__name__, file_path)
                raise

            self._notify_progress(progress_callback, 30, "文件读取完成，正在进行智能提取...")
            self._notify_progress(progress_callback, 50, "正在使用AI分析简历结构...")

            try:
                parsed_data = self.llm_parser.parse_resume(raw_content, [], category=category)
                from_llm = True
            except Exception as exc:
                logger.warning(
                    "LLM parsing failed, falling back to regex parser | exc_type=%s | file=%s",
                    type(exc).__name__,
                    file_path,
                )
                parsed_data = _local_parse(raw_content, category=category)
                from_llm = False

        # Normalize output: ensure camelCase keys
        self._notify_progress(progress_callback, 80, "结构分析完成，正在整理信息...")

        if not from_llm:
            # Regex fallback outputs snake_case — normalize to camelCase
            parsed_data = _normalize_resume_data(parsed_data)

        self._notify_progress(progress_callback, 100, "解析完成")

        return parsed_data, raw_content
