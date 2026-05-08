import { useEffect, useState, useRef } from "react";

/**
 * Custom hook for real-time agent execution streaming via WebSocket.
 * 
 * Connects to the WebSocket endpoint and receives live execution events
 * as the AI processes user queries.
 * 
 * @param {string} employeeId - The employee ID to stream events for
 * @returns {Array} events - Array of execution events (nodes)
 */
export default function useAgentStream(employeeId) {
  const [events, setEvents] = useState([]);
  const wsRef = useRef(null);
  const reconnectTimeoutRef = useRef(null);

  useEffect(() => {
    if (!employeeId) return;

    // Function to connect WebSocket
    const connect = () => {
      // Create WebSocket connection
      const ws = new WebSocket(`ws://localhost:8000/ws/agent/${employeeId}`);
      wsRef.current = ws;

      ws.onopen = () => {
        console.log("✅ WebSocket connected for employee:", employeeId);
      };

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          console.log("📤 Received event:", data);

          // Add event to list
          setEvents((prev) => {
            // Check if this is an update to existing node
            if (data.type === "update") {
              return prev.map((e, i) =>
                String(i) === data.node_id
                  ? { ...e, status: data.status, data: { ...e.data, ...data.data } }
                  : e
              );
            }
            
            // Add new node/edge
            return [...prev, data];
          });
        } catch (err) {
          console.error("❌ Failed to parse WebSocket message:", err);
        }
      };

      ws.onerror = (error) => {
        console.error("❌ WebSocket error:", error);
      };

      ws.onclose = () => {
        console.log("❌ WebSocket disconnected");
        
        // Attempt to reconnect after 2 seconds
        reconnectTimeoutRef.current = setTimeout(() => {
          console.log("🔄 Reconnecting WebSocket...");
          connect();
        }, 2000);
      };
    };

    // Initial connection
    connect();

    // Cleanup on unmount
    return () => {
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current);
      }
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, [employeeId]);

  // Function to clear events (useful when starting new conversation)
  const clearEvents = () => {
    setEvents([]);
  };

  return { events, clearEvents };
}
