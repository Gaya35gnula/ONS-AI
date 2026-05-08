import { useState, useEffect, useRef } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { NotificationService, clearUnreadCount } from "../services/notifications";
import "../styles/chat.css";

export default function ChatEmployee() {
  const { employeeId } = useParams();
  const navigate = useNavigate();
  
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [employee, setEmployee] = useState(null);
  const [error, setError] = useState("");
  const [aiMessageCount, setAiMessageCount] = useState(0);
  
  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  useEffect(() => {
    fetchEmployee();
    // Clear unread count when opening chat
    clearUnreadCount(employeeId);
  }, [employeeId]);

  const fetchEmployee = async () => {
    try {
      const response = await fetch(`/api/employees/${employeeId}`, {
        headers: {
          "Authorization": `Bearer ${localStorage.getItem("token")}`
        }
      });
      
      if (response.ok) {
        const data = await response.json();
        setEmployee(data);
        
        // Add welcome message
        setMessages([{
          id: "welcome",
          role: "assistant",
          content: `Hi! I'm ${data.name}, your AI ${data.role}. I have access to company knowledge and can help answer your questions. What would you like to know?`,
          timestamp: new Date().toISOString()
        }]);
      } else {
        setError(`Employee not found (ID: ${employeeId})`);
        setEmployee({ 
          name: "AI Assistant", 
          role: "Support Agent",
          id: employeeId 
        });
        setMessages([{
          id: "welcome",
          role: "assistant",
          content: `Hi! I'm your AI Assistant. How can I help you today?`,
          timestamp: new Date().toISOString()
        }]);
      }
    } catch (err) {
      console.error("Failed to load employee:", err);
      setError("Failed to load employee");
      // Set a default employee so chat still works
      setEmployee({ 
        name: "AI Assistant", 
        role: "Support Agent",
        id: employeeId 
      });
      setMessages([{
        id: "welcome",
        role: "assistant",
        content: `Hi! I'm your AI Assistant. How can I help you today?`,
        timestamp: new Date().toISOString()
      }]);
    }
  };

  const handleSend = async () => {
    if (!input.trim() || loading) return;

    const userMessage = {
      id: Date.now().toString(),
      role: "user",
      content: input.trim(),
      timestamp: new Date().toISOString()
    };

    setMessages(prev => [...prev, userMessage]);
    setInput("");
    setLoading(true);
    setError("");

    try {
      const response = await fetch("/api/knowledge/query", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Authorization": `Bearer ${localStorage.getItem("token")}`
        },
        body: JSON.stringify({
          employee_id: employeeId,
          query: userMessage.content,
          conversation_history: messages.slice(-5).map(m => ({
            role: m.role,
            content: m.content
          }))
        })
      });

      if (!response.ok) {
        throw new Error("Failed to get response");
      }

      const data = await response.json();
      
      const aiMessage = {
        id: (Date.now() + 1).toString(),
        role: "assistant",
        content: data.answer,
        sources: data.sources || [],
        context_used: data.context_used,
        timestamp: new Date().toISOString()
      };

      setMessages(prev => [...prev, aiMessage]);
      setAiMessageCount(prev => prev + 1);
      
      // Send browser notification if page is not focused
      if (employee && document.hidden) {
        NotificationService.notifyNewMessage(
          employee.name,
          data.answer,
          employeeId
        );
      }
    } catch (err) {
      setError(err.message || "Failed to send message");
      
      // Add error message to chat
      const errorMessage = {
        id: (Date.now() + 1).toString(),
        role: "assistant",
        content: "I apologize, but I encountered an error processing your question. Please try again.",
        isError: true,
        timestamp: new Date().toISOString()
      };
      setMessages(prev => [...prev, errorMessage]);
    } finally {
      setLoading(false);
      inputRef.current?.focus();
    }
  };

  const handleKeyPress = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  if (!employee) {
    return (
      <div className="chat-container">
        <div className="chat-loading">
          <div className="loading-spinner"></div>
          <h3>Connecting to AI Employee...</h3>
          <p>Please wait a moment</p>
        </div>
      </div>
    );
  }

  return (
    <div className="chat-container">
      {/* Header */}
      <div className="chat-header">
        <button className="back-button" onClick={() => navigate(-1)}>
          ← Back
        </button>
        <div className="employee-info">
          <div className="employee-avatar">
            {employee.name.charAt(0).toUpperCase()}
          </div>
          <div>
            <h2 className="employee-name">{employee.name}</h2>
            <p className="employee-role">{employee.role}</p>
          </div>
        </div>
        <div className="chat-header-right">
          {aiMessageCount > 0 && (
            <div className="chat-message-counter">
              <span className="chat-message-counter-icon">💬</span>
              <span className="chat-message-counter-text">
                {aiMessageCount} {aiMessageCount === 1 ? 'message' : 'messages'} from AI
              </span>
            </div>
          )}
          <div className="status-indicator">
            <span className="status-dot"></span>
            Online
          </div>
        </div>
      </div>

      {/* Messages */}
      <div className="chat-messages">
        {messages.map((message) => (
          <div
            key={message.id}
            className={`message ${message.role === "user" ? "user-message" : "ai-message"} ${message.isError ? "error-message" : ""}`}
          >
            {message.role === "assistant" && (
              <div className="message-avatar">
                {employee.name.charAt(0).toUpperCase()}
              </div>
            )}
            
            <div className="message-content">
              <div className="message-text">{message.content}</div>
              
              {message.sources && message.sources.length > 0 && (
                <div className="message-sources">
                  <div className="sources-label">📚 Sources:</div>
                  <div className="sources-list">
                    {message.sources.map((source, idx) => (
                      <span key={idx} className="source-tag">
                        {source}
                      </span>
                    ))}
                  </div>
                </div>
              )}
              
              <div className="message-time">
                {new Date(message.timestamp).toLocaleTimeString([], { 
                  hour: '2-digit', 
                  minute: '2-digit' 
                })}
              </div>
            </div>

            {message.role === "user" && (
              <div className="message-avatar user-avatar">
                You
              </div>
            )}
          </div>
        ))}
        
        {loading && (
          <div className="message ai-message">
            <div className="message-avatar">
              {employee.name.charAt(0).toUpperCase()}
            </div>
            <div className="message-content">
              <div className="typing-indicator">
                <span></span>
                <span></span>
                <span></span>
              </div>
            </div>
          </div>
        )}
        
        <div ref={messagesEndRef} />
      </div>

      {/* Input */}
      <div className="chat-input-container">
        {error && (
          <div className="chat-error">
            ⚠️ {error}
          </div>
        )}
        
        <div className="chat-input-wrapper">
          <textarea
            ref={inputRef}
            className="chat-input"
            placeholder={`Ask ${employee.name} a question...`}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyPress={handleKeyPress}
            rows={1}
            disabled={loading}
          />
          <button
            className="send-button"
            onClick={handleSend}
            disabled={!input.trim() || loading}
          >
            {loading ? "..." : "→"}
          </button>
        </div>
        
        <div className="chat-hint">
          Press Enter to send, Shift+Enter for new line
        </div>
      </div>
    </div>
  );
}
