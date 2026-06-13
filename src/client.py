import time

import httpx
import streamlit as st


API_BASE_URL = "http://127.0.0.1:8000/api/v1"


st.title("Islah Project File Upload Client")
st.write("Upload PDF, TXT, JSONL, or DOCX files under a specific project_id")


project_id = st.text_input(
    "Project ID",
    placeholder="example: project_fiqh_001",
)

files = st.file_uploader(
    "Choose files",
    type=["pdf", "txt", "jsonl", "docx"],
    accept_multiple_files=True,
)


def upload_files(project_id: str, files_to_upload):
    """
    Upload files to:
    POST /api/v1/projects/{project_id}/upload
    """
    url = f"{API_BASE_URL}/projects/{project_id}/upload"

    with httpx.Client(timeout=None, trust_env=False) as client:
        response = client.post(
            url,
            files=files_to_upload,
        )

    return response


if st.button("Submit"):
    if not project_id:
        st.warning("⚠️ Please enter project_id first.")

    elif not files:
        st.warning("⚠️ No files uploaded.")

    else:
        files_to_upload = [
            (
                "files",
                (
                    file.name,
                    file.getvalue(),
                    file.type or "application/octet-stream",
                ),
            )
            for file in files
        ]

        st.write(f"Uploading {len(files)} file(s) to project: `{project_id}`")

        start_time = time.time()

        try:
            response = upload_files(
                project_id=project_id,
                files_to_upload=files_to_upload,
            )

            upload_time = time.time() - start_time

            if response.status_code == 200 or response.status_code == 202:
                st.success("✅ Upload successful!")
                st.write(f"**Upload Time:** {upload_time:.2f} seconds")

                try:
                    st.json(response.json())
                except Exception:
                    st.write(response.text)

            else:
                st.error(f"❌ Upload failed with status code: {response.status_code}")

                try:
                    st.json(response.json())
                except Exception:
                    st.write(response.text)

        except httpx.RequestError as e:
            st.error(f"❌ Error during upload: {str(e)}")