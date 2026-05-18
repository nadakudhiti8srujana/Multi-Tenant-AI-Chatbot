import sys, os
sys.path.append(os.getcwd())

from app import app

print("Simulating file upload to /upload endpoint...")

# Create a test client
with app.test_client() as client:
    # Setup user session
    with client.session_transaction() as sess:
        sess['user'] = 'shiva'
        sess['tenant'] = 'mount'
    
    # Create a mock text file to upload
    import io
    test_file_data = io.BytesIO(b"TechNova Global Solutions is a leading AI enterprise report that details deep tech insights.")
    
    response = client.post(
        '/upload',
        data={
            'document': (test_file_data, 'technova_test.txt')
        },
        content_type='multipart/form-data'
    )
    
    print(f"Status Code: {response.status_code}")
    print(f"Response Headers: {response.headers}")
    try:
        print(f"Response Data: {response.data.decode('utf-8')}")
    except Exception as e:
        print(f"Could not decode response: {e}")
