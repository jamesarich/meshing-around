# Tool Library module for the bot
# K7MHI Kelly Keeton 2024

import sqlite3
from modules.log import *
import time

# Database setup
tool_library_db = 'data/tool_library.db'

def initialize_database():
    """Initializes the tool library database and creates tables if they don't exist."""
    conn = sqlite3.connect(tool_library_db)
    c = conn.cursor()
    # Tools table
    c.execute('''CREATE TABLE IF NOT EXISTS tools
                 (tool_id INTEGER PRIMARY KEY,
                  name TEXT NOT NULL,
                  description TEXT,
                  owner_id INTEGER NOT NULL,
                  available BOOLEAN DEFAULT TRUE)''')
    # Tool requests table
    c.execute('''CREATE TABLE IF NOT EXISTS tool_requests
                 (request_id INTEGER PRIMARY KEY,
                  tool_id INTEGER NOT NULL,
                  requester_id INTEGER NOT NULL,
                  owner_id INTEGER NOT NULL,
                  status TEXT DEFAULT 'pending',
                  request_timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                  FOREIGN KEY (tool_id) REFERENCES tools (tool_id))''')
    # Tool transactions table
    c.execute('''CREATE TABLE IF NOT EXISTS tool_transactions
                 (transaction_id INTEGER PRIMARY KEY,
                  tool_id INTEGER NOT NULL,
                  borrower_id INTEGER NOT NULL,
                  checkout_timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                  checkin_timestamp DATETIME,
                  FOREIGN KEY (tool_id) REFERENCES tools (tool_id))''')
    conn.commit()
    conn.close()
    logger.debug("System: Ensured data/tool_library.db exists with required tables")

# Initialize the database on module load
initialize_database()

def add_tool(name, description, owner_id):
    """Adds a new tool to the library."""
    conn = sqlite3.connect(tool_library_db)
    c = conn.cursor()
    c.execute("INSERT INTO tools (name, description, owner_id) VALUES (?, ?, ?)",
              (name, description, owner_id))
    conn.commit()
    conn.close()
    return f"Tool '{name}' has been added to the library."

def list_tools():
    """Lists all available tools in the library."""
    conn = sqlite3.connect(tool_library_db)
    c = conn.cursor()
    c.execute("SELECT name, description, owner_id FROM tools WHERE available = TRUE")
    tools = c.fetchall()
    conn.close()
    if not tools:
        return "No tools are currently available."
    tool_list = "Available tools:\n"
    for tool in tools:
        tool_list += f"- {tool[0]}: {tool[1]} (Owner: {tool[2]})\n"
    return tool_list

def request_tool(tool_name, requester_id):
    """Requests a tool from the library."""
    conn = sqlite3.connect(tool_library_db)
    c = conn.cursor()
    c.execute("SELECT tool_id, owner_id FROM tools WHERE name = ? AND available = TRUE", (tool_name,))
    tool = c.fetchone()
    if not tool:
        return f"Tool '{tool_name}' is not available."
    tool_id, owner_id = tool
    c.execute("INSERT INTO tool_requests (tool_id, requester_id, owner_id) VALUES (?, ?, ?)",
              (tool_id, requester_id, owner_id))
    conn.commit()
    conn.close()
    return f"Your request for '{tool_name}' has been sent to the owner."

def handle_request(request_id, owner_id, action):
    """Handles a tool request (approve or deny)."""
    conn = sqlite3.connect(tool_library_db)
    c = conn.cursor()
    c.execute("SELECT tool_id, requester_id FROM tool_requests WHERE request_id = ? AND owner_id = ? AND status = 'pending'",
              (request_id, owner_id))
    request = c.fetchone()
    if not request:
        return "Invalid request ID or you are not the owner."
    tool_id, requester_id = request
    if action == 'approve':
        c.execute("UPDATE tool_requests SET status = 'approved' WHERE request_id = ?", (request_id,))
        c.execute("UPDATE tools SET available = FALSE WHERE tool_id = ?", (tool_id,))
        conn.commit()
        conn.close()
        return f"Request {request_id} approved. The tool is now reserved for the requester."
    elif action == 'deny':
        c.execute("UPDATE tool_requests SET status = 'denied' WHERE request_id = ?", (request_id,))
        conn.commit()
        conn.close()
        return f"Request {request_id} denied."
    else:
        conn.close()
        return "Invalid action. Use 'approve' or 'deny'."

def borrow_tool(tool_name, borrower_id):
    """Marks a tool as borrowed."""
    conn = sqlite3.connect(tool_library_db)
    c = conn.cursor()
    c.execute("SELECT t.tool_id FROM tools t JOIN tool_requests tr ON t.tool_id = tr.tool_id "
              "WHERE t.name = ? AND tr.requester_id = ? AND tr.status = 'approved'",
              (tool_name, borrower_id))
    tool = c.fetchone()
    if not tool:
        return "You do not have an approved request for this tool."
    tool_id = tool[0]
    c.execute("INSERT INTO tool_transactions (tool_id, borrower_id) VALUES (?, ?)", (tool_id, borrower_id))
    conn.commit()
    conn.close()
    return f"You have borrowed '{tool_name}'. Please return it when you are finished."

def return_tool(tool_name, borrower_id):
    """Marks a tool as returned."""
    conn = sqlite3.connect(tool_library_db)
    c = conn.cursor()
    c.execute("SELECT tt.transaction_id, tt.tool_id FROM tool_transactions tt JOIN tools t ON tt.tool_id = t.tool_id "
              "WHERE t.name = ? AND tt.borrower_id = ? AND tt.checkin_timestamp IS NULL",
              (tool_name, borrower_id))
    transaction = c.fetchone()
    if not transaction:
        return "You do not have this tool checked out."
    transaction_id, tool_id = transaction
    c.execute("UPDATE tool_transactions SET checkin_timestamp = CURRENT_TIMESTAMP WHERE transaction_id = ?", (transaction_id,))
    c.execute("UPDATE tools SET available = TRUE WHERE tool_id = ?", (tool_id,))
    conn.commit()
    conn.close()
    return f"Thank you for returning '{tool_name}'."

def process_tool_command(message, user_id):
    """Processes a tool library command."""
    parts = message.lower().split()
    command = parts[0]

    if command == "tooladd":
        try:
            name = parts[1]
            description = " ".join(parts[2:])
            return add_tool(name, description, user_id)
        except IndexError:
            return "Usage: tooladd <name> <description>"
    elif command == "toollist":
        return list_tools()
    elif command == "toolrequest":
        try:
            tool_name = parts[1]
            return request_tool(tool_name, user_id)
        except IndexError:
            return "Usage: toolrequest <tool_name>"
    elif command == "toolapprove":
        try:
            request_id = int(parts[1])
            return handle_request(request_id, user_id, 'approve')
        except (IndexError, ValueError):
            return "Usage: toolapprove <request_id>"
    elif command == "tooldeny":
        try:
            request_id = int(parts[1])
            return handle_request(request_id, user_id, 'deny')
        except (IndexError, ValueError):
            return "Usage: tooldeny <request_id>"
    elif command == "toolborrow":
        try:
            tool_name = parts[1]
            return borrow_tool(tool_name, user_id)
        except IndexError:
            return "Usage: toolborrow <tool_name>"
    elif command == "toolreturn":
        try:
            tool_name = parts[1]
            return return_tool(tool_name, user_id)
        except IndexError:
            return "Usage: toolreturn <tool_name>"
    else:
        return "Invalid tool command. Supported commands: tooladd, toollist, toolrequest, toolapprove, tooldeny, toolborrow, toolreturn"