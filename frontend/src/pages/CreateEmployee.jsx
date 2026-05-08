import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { createEmployee } from "../services/api";

import Stepper from "../components/Stepper";
import StepCompany from "../components/StepCompany";
import StepEmployee from "../components/StepEmployee";
import StepTools from "../components/StepTools";
import StepPermissions from "../components/StepPermissions";
import StepReview from "../components/StepReview";

import "../styles/create.css";

export default function CreateEmployee() {
  const navigate = useNavigate();
  const [step, setStep] = useState(0);
  const [data, setData] = useState({});
  const [error, setError] = useState("");

  const next = () => setStep(step + 1);
  const back = () => setStep(step - 1);

  const handleSave = async (finalData) => {
    try {
      const employeeData = {
        name: finalData.employee,
        role: finalData.role,
        goal: finalData.goal,
        workflow: finalData.workflow,
        tools: finalData.tools || [],
        permissions: finalData.permissions,
        require_approval: finalData.requireApproval || false,
        metadata: {
          company: finalData.company,
          industry: finalData.industry,
          style: finalData.style,
          members: finalData.members || [],
          accessType: finalData.accessType || "all",
          allowedUsers: finalData.allowedUsers || []
        }
      };
      
      // Add custom tool training data if provided
      if (finalData.customTool) {
        employeeData.custom_training = {
          tool_name: finalData.customTool.name,
          api_endpoint: finalData.customTool.apiEndpoint,
          auth_type: finalData.customTool.authType,
          instructions: finalData.customTool.instructions,
          documents: finalData.customTool.documents || []
        };
      }
      
      await createEmployee(employeeData);

      setTimeout(() => {
        navigate("/");
      }, 1500);
    } catch (err) {
      throw new Error(err.message || "Failed to create employee");
    }
  };

  return (
    <div className="container">
      <div className="page-header">
        <h1 className="page-title">Create AI Employee</h1>
        <p className="page-subtitle">Configure a new autonomous AI employee for your workspace</p>
      </div>

      <Stepper step={step} />

      {error && <div className="error-message">{error}</div>}

      {step === 0 && <StepCompany data={data} setData={setData} next={next} />}
      {step === 1 && <StepEmployee data={data} setData={setData} next={next} back={back} />}
      {step === 2 && <StepTools data={data} setData={setData} next={next} back={back} />}
      {step === 3 && <StepPermissions data={data} setData={setData} next={next} back={back} />}
      {step === 4 && <StepReview data={data} back={back} onSave={handleSave} />}
    </div>
  );
}
