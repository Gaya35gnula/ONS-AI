import { useEffect, useState } from "react";
import ReactFlow, { Background, Controls, MiniMap, useNodesState, useEdgesState } from "reactflow";
import "reactflow/dist/style.css";
import { FiTool, FiCheckCircle, FiAlertCircle, FiMessageSquare, FiZap } from "react-icons/fi";
import { BiBot } from "react-icons/bi";
import { AiOutlineFileSearch } from "react-icons/ai";
import { wsService, WS_EVENTS } from "../services/websocket";

// Custom node component with animations and status
function LiveNode({ data }) {
  const [pulse, setPulse] = useState(data.status === "running");

  useEffect(() => {
    setPulse(data.status === "running");
  }, [data.status]);

  // Get icon based on node type
  const getIcon = () => {
    switch (data.node_type) {
      case "chat":
        return <FiMessageSquare size={20} />;
      case "thinking":
        return <BiBot size={20} />;
      case "rag":
        return <AiOutlineFileSearch size={20} />;
      case "tool":
        return <FiTool size={20} />;
      default:
        return <FiZap size={20} />;
    }
  };

  // Get status icon
  const getStatusIcon = () => {
    if (data.status === "done") {
      return <FiCheckCircle size={16} style={{ color: "#00ff88" }} />;
    }
    if (data.status === "failed") {
      return <FiAlertCircle size={16} style={{ color: "#ff4444" }} />;
    }
    return null;
  };

  return (
    <div className={`live-node ${data.status} ${pulse ? "pulse" : ""}`}>
      <div className="live-node-icon">{getIcon()}</div>
      <div className="live-node-content">
        <div className="live-node-label">{data.label}</div>
        {getStatusIcon() && <div className="live-node-status">{getStatusIcon()}</div>}
      </div>
    </div>
  );
}

const nodeTypes = {
  default: LiveNode,
  chat: LiveNode,
  thinking: LiveNode,
  rag: LiveNode,
  tool: LiveNode,
};

// Get node color for minimap
function getNodeColor(node) {
  if (node.data.status === "done") return "#00ff88";
  if (node.data.status === "failed") return "#ff4444";
  if (node.data.status === "running") return "#ffaa00";
  return "#666";
}

export default function LiveExecutionGraph({ events: initialEvents, executionId }) {
  const [nodes, setNodes, onNodesChange] = useNodesState([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState([]);
  const [events, setEvents] = useState(initialEvents || []);

  // Listen to WebSocket for real-time updates
  useEffect(() => {
    const unsubStart = wsService.on(WS_EVENTS.EXECUTION_START, (data) => {
      if (!executionId || data.execution_id === executionId) {
        setEvents([]);
      }
    });

    const unsubStep = wsService.on(WS_EVENTS.EXECUTION_STEP, (data) => {
      if (!executionId || data.execution_id === executionId) {
        const newEvent = {
          type: "node",
          node_type: data.step_type,
          label: data.step_name,
          status: data.status || "running",
          data: data.data
        };
        
        setEvents(prev => {
          const existingIndex = prev.findIndex(e => e.label === newEvent.label);
          if (existingIndex >= 0) {
            const updated = [...prev];
            updated[existingIndex] = newEvent;
            return updated;
          }
          return [...prev, newEvent];
        });
      }
    });

    const unsubComplete = wsService.on(WS_EVENTS.EXECUTION_COMPLETE, (data) => {
      if (!executionId || data.execution_id === executionId) {
        // Mark all nodes as complete
        setEvents(prev => prev.map(e => ({ ...e, status: "done" })));
      }
    });

    const unsubError = wsService.on(WS_EVENTS.EXECUTION_ERROR, (data) => {
      if (!executionId || data.execution_id === executionId) {
        // Mark error node
        setEvents(prev => prev.map(e => 
          e.label === data.step_name ? { ...e, status: "failed" } : e
        ));
      }
    });

    return () => {
      unsubStart();
      unsubStep();
      unsubComplete();
      unsubError();
    };
  }, [executionId]);

  // Convert events to ReactFlow nodes and edges
  useEffect(() => {
    if (!events || events.length === 0) {
      setNodes([]);
      setEdges([]);
      return;
    }

    const newNodes = [];
    const newEdges = [];

    events.forEach((event, index) => {
      if (event.type === "node") {
        // Create node
        const node = {
          id: String(index),
          type: event.node_type || "default",
          data: {
            label: event.label,
            status: event.status,
            node_type: event.node_type,
            ...event.data,
          },
          position: { x: 50, y: index * 100 },
        };
        newNodes.push(node);

        // Create edge to previous node
        if (index > 0) {
          const edge = {
            id: `${index - 1}-${index}`,
            source: String(index - 1),
            target: String(index),
            animated: event.status === "running" || event.status === "done",
            style: {
              stroke: event.status === "failed" ? "#ff4444" : "#00ff88",
              strokeWidth: 2,
            },
          };
          newEdges.push(edge);
        }
      }
    });

    setNodes(newNodes);
    setEdges(newEdges);
  }, [events, setNodes, setEdges]);

  // Empty state
  if (!events || events.length === 0) {
    return (
      <div className="live-graph-empty">
        <BiBot size={48} style={{ opacity: 0.3 }} />
        <p>Waiting for AI execution...</p>
        <p className="hint">Live nodes will appear here as the AI works</p>
      </div>
    );
  }

  return (
    <div className="live-execution-graph">
      <div className="live-graph-header">
        <h3>
          <FiZap style={{ display: "inline", marginRight: "8px" }} />
          Live Execution Timeline
        </h3>
        <span className="live-indicator">
          <span className="live-dot"></span>
          LIVE
        </span>
      </div>

      <div className="live-graph-container">
        <ReactFlow
          nodes={nodes}
          edges={edges}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          nodeTypes={nodeTypes}
          fitView
          minZoom={0.5}
          maxZoom={1.5}
        >
          <Background color="#333" gap={16} />
          <Controls />
          <MiniMap nodeColor={getNodeColor} />
        </ReactFlow>
      </div>

      <div className="live-graph-legend">
        <div>
          <div className="legend-icon running"></div>
          Running
        </div>
        <div>
          <div className="legend-icon done"></div>
          Done
        </div>
        <div>
          <div className="legend-icon failed"></div>
          Failed
        </div>
      </div>
    </div>
  );
}
