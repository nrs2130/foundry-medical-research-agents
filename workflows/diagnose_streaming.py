"""Test agent with streaming enabled like the playground might use."""
from medical_affairs_agents import get_client
import time

client = get_client()
openai_client = client.get_openai_client()

AGENT_NAME = "PubMed-agent"
TEST_QUERY = "Search for 2 recent papers on semaglutide"

print(f"Testing agent: {AGENT_NAME} with STREAMING")
print(f"Query: {TEST_QUERY}")
print("=" * 60)

# Create conversation
print("\n1. Creating conversation...")
conversation = openai_client.conversations.create()
print(f"   Conversation ID: {conversation.id}")

# Call with streaming
print("\n2. Calling agent with stream=True...")
start = time.time()
try:
    response_stream = openai_client.responses.create(
        conversation=conversation.id,
        extra_body={"agent": {"name": AGENT_NAME, "type": "agent_reference"}},
        input=TEST_QUERY,
        stream=True
    )
    
    print("   Streaming response:")
    full_text = ""
    for event in response_stream:
        event_type = type(event).__name__
        if hasattr(event, 'delta'):
            if hasattr(event.delta, 'content'):
                for c in event.delta.content:
                    if hasattr(c, 'text'):
                        full_text += c.text
                        print(c.text, end='', flush=True)
        elif hasattr(event, 'type'):
            print(f"\n   [Event: {event.type}]", end='')
    
    elapsed = time.time() - start
    print(f"\n\n   ✅ Completed in {elapsed:.1f}s")
    print(f"   Total text length: {len(full_text)}")
    
except Exception as e:
    elapsed = time.time() - start
    print(f"\n   ❌ Failed after {elapsed:.1f}s")
    print(f"   Error: {e}")

# Cleanup
print("\n3. Cleaning up...")
try:
    openai_client.conversations.delete(conversation_id=conversation.id)
    print("   Done")
except Exception as e:
    print(f"   Warning: {e}")
