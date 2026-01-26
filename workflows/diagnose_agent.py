"""Diagnostic script to test agent calls with detailed logging."""
from medical_affairs_agents import get_client
import time

client = get_client()
openai_client = client.get_openai_client()

AGENT_NAME = "PubMed-agent"
TEST_QUERY = "Search for 3 recent papers on semaglutide"

print(f"Testing agent: {AGENT_NAME}")
print(f"Query: {TEST_QUERY}")
print("=" * 60)

# Create conversation
print("\n1. Creating conversation...")
conversation = openai_client.conversations.create()
print(f"   Conversation ID: {conversation.id}")

# First call (might fail/initialize)
print("\n2. First agent call (initialization)...")
start = time.time()
try:
    response1 = openai_client.responses.create(
        conversation=conversation.id,
        extra_body={"agent": {"name": AGENT_NAME, "type": "agent_reference"}},
        input=TEST_QUERY,
        stream=False
    )
    elapsed = time.time() - start
    print(f"   ✅ Success in {elapsed:.1f}s")
    print(f"   Response type: {type(response1)}")
    print(f"   Response ID: {response1.id}")
    if hasattr(response1, 'output'):
        output_text = ""
        for item in response1.output:
            if hasattr(item, 'content'):
                for c in item.content:
                    if hasattr(c, 'text'):
                        output_text += c.text
        print(f"   Output preview: {output_text[:200]}...")
except Exception as e:
    elapsed = time.time() - start
    print(f"   ❌ Failed after {elapsed:.1f}s")
    print(f"   Error: {e}")

# Wait a moment
print("\n3. Waiting 3 seconds...")
time.sleep(3)

# Second call (should work like playground)
print("\n4. Second agent call (after warm-up)...")
start = time.time()
try:
    response2 = openai_client.responses.create(
        conversation=conversation.id,
        extra_body={"agent": {"name": AGENT_NAME, "type": "agent_reference"}},
        input="Now search for papers on GLP-1 receptor agonists",
        stream=False
    )
    elapsed = time.time() - start
    print(f"   ✅ Success in {elapsed:.1f}s")
    if hasattr(response2, 'output'):
        output_text = ""
        for item in response2.output:
            if hasattr(item, 'content'):
                for c in item.content:
                    if hasattr(c, 'text'):
                        output_text += c.text
        print(f"   Output preview: {output_text[:300]}...")
except Exception as e:
    elapsed = time.time() - start
    print(f"   ❌ Failed after {elapsed:.1f}s")
    print(f"   Error: {e}")

# Cleanup
print("\n5. Cleaning up conversation...")
try:
    openai_client.conversations.delete(conversation_id=conversation.id)
    print("   Done")
except Exception as e:
    print(f"   Warning: {e}")
