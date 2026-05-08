/**
 * 🔥 EXECUTION GRAPH
 * Visual timeline of AI employee's thinking and actions
 * 
 * Shows:
 * - User queries
 * - AI decisions
 * - Tool executions
 * - Success/failure status
 * 
 * This is NOT a boring log list - it's a visual story of what the AI did.
 */
import { useCallback, useState } from "react";
import ReactFlow, { 
  Background, 
  Controls, 
  MiniMap,
  useNodesState,
  useEdgesState,
} from "reactflow";
import "reactflow/dist/style.css";
import { FiCheckCircle, FiAlertCircle, FiTool, FiMessageSquare, FiZap, FiShield } from "react-icons/fi";
import { BiBot } from "react-icons/bi";
import "../styles/execution-graph.css";

// Custom node component
function CustomNode({ data }) {
  const [showDetails, setShowDetails] = useState(false);
  
  // Determine icon based on node type
  const getIcon = () => {
    switch (data.type) {
      case "tool":
        return <FiTool />;
      case "llm_decision":
        return <BiBot />;
      case "approval":
        return <FiShield />;
      case "chat":
        return <FiMessageSquare />;
      default:
        return <FiZap />;
    }
  };
  
  // Determine status icon
  const getStatusIcon = () => {
    if (data.status === "success") {
      return <FiCheckCircle className="status-icon success" />;
    } else if (data.status === "failed") {
      return <FiAlertCircle className="status-icon failed" />;
    }
    return null;
  };
  
  return (
    <div 
      className={`custom-node ${data.status}`}
      onClick={() => setShowDetails(!showDetails)}
    >
      <div className="node-header">
        <div className="node-icon">{getIcon()}</div>
        <div className="node-label">{data.label}</div>
        <div className="node-status">{getStatusIcon()}</div>
      </div>
      
      {showDetails && (
        <div className="node-details">
          {data.tool_name && (
            <div className="detail-row">
              <strong>Tool:</strong> {data.tool_name}
            </div>
          )}
          {data.action_name && (
            <div className="detail-row">
              <strong>Action:</strong> {data.action_name}
            </div>
          )}
          {data.input && Object.keys(data.input).length > 0 && (
            <div className="detail-row">
              <strong>Input:</strong>
              <pre>{JSON.stringify(data.input, null, 2)}</pre>
            </div>
          )}
          {data.output && Object.keys(data.output).length > 0 && (
            <div className="detail-row">
              <strong>Output:</strong>
              <pre>{JSON.stringify(data.output, null, 2)}</pre>
            </div>
          )}
          {data.error && (
            <div className="detail-row error">
              <strong>Error:</strong> {data.error}
            </div>
          )}
          {data.created_at && (
            <div className="detail-row">
              <strong>Time:</strong> {new Date(data.created_at).toLocaleString()}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

const nodeTypes = {
  tool: CustomNode,
  llm_decision: CustomNode,
  approval: CustomNode,
  chat: CustomNode,
  default: CustomNode,
};

export default function ExecutionGraph({ graphData }) {
  const [nodes, setNodes, onNodesChange] = useNodesState([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState([]);
  
  // Update nodes and edges when graphData changes
  useState(() => {
    if (graphData && graphData.nodes) {
      // Map nodes to use custom node type
      const mappedNodes = graphData.nodes.map(node => ({
        ...node,
        type: node.type || "default",
        data: {
          ...node.data,
          type: node.type,
        },
      }));
      setNodes(mappedNodes);
    }
    
    if (graphData && graphData.edges) {
      setEdges(graphData.edges);
    }
  }, [graphData]);
  
  // Empty state
  if (!graphData || !graphData.nodes || graphData.nodes.length === 0) {
    return (
      <div className="execution-graph-empty">
        <BiBot size={48} style={{ opacity: 0.3 }} />
        <p>No execution history yet</p>
        <p className="hint">Actions will appear here as the AI works</p>
      </div>
    );
  }
  
  return (
    <div className="execution-graph">
      <div className="graph-header">
        <h3>
          <FiZap style={{ display: "inline", marginRight: "8px" }} />
          Execution Timeline
        </h3>
        <span className="node-count">{graphData.count} steps</span>
      </div>
      
      <div className="graph-container">
        <ReactFlow
          nodes={nodes}
          edges={edges}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          nodeTypes={nodeTypes}
          fitView
          attributionPosition="bottom-left"
        >
          <Background color="#333" gap={16} />
          <Controls />
          <MiniMap
            nodeColor={(node) => {
              if (node.data?.status === "success") return "#00ff88";
              if (node.data?.status === "failed") return "#ff4444";
              return "#666";
            }}
            maskColor="rgba(0, 0, 0, 0.8)"
          />
        </ReactFlow>
      </div>
      
      <div className="graph-legend">
        <div className="legend-item">
          <FiCheckCircle style={{ color: "#00ff88" }} />
          <span>Success</span>
        </div>
        <div className="legend-item">
          <FiAlertCircle style={{ color: "#ff4444" }} />
          <span>Failed</span>
        </div>
        <div className="legend-item">
          <FiTool style={{ color: "#00aaff" }} />
          <span>Tool</span>
        </div>
        <div className="legend-item">
          <BiBot style={{ color: "#aa00ff" }} />
          <span>AI Decision</span>
        </div>
      </div>
    </div>
  );
}
