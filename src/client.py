import httpx
import streamlit as st
import asyncio
import time


st.title("FastAPI Generate Text & File Upload Client")
st.write("Upload multiple files to FastAPI")

# Allow multiple file uploads
files = st.file_uploader(
    "Choose files", 
    type=["pdf", "jpg", "png", "txt", "docx"], 
    accept_multiple_files=True
)


def upload_files(files_to_upload):
    """Sync function to upload files"""
    with httpx.Client(timeout=None,trust_env=False) as client:
        response = client.post(
            "http://127.0.0.1:8000/api/v1/upload",
            files=files_to_upload,
        )
        return response

if st.button("Submit"):
    if files:
        # Prepare files for upload
        files_to_upload = [
            ("files", (file.name, file.getvalue(), file.type)) 
            for file in files
        ]
        
        st.write(f"Uploading {len(files)} file(s)...")
        
        # Start timer
        start_time = time.time()
        
        try:
            # Run sync function
            response = upload_files(files_to_upload)
            
            # End timer
            end_time = time.time()
            upload_time = end_time - start_time
            
            # Display results
            if response.status_code == 200:
                st.success(f"✅ Upload successful!")
                st.write(f"**Upload Time:** {upload_time:.2f} seconds")
                st.write(f"**Response:** {response.text}")
            else:
                st.error(f"❌ Upload failed with status code: {response.status_code}")
                st.write(response.text)
                
        except httpx.RequestError as e:
            st.error(f"❌ Error during upload: {str(e)}")
            
    else:
        st.warning("⚠️ No files uploaded.")
