import React from 'react';
import { FiX } from 'react-icons/fi';
import '../styles/ChatControls.css';

const ChatControls = ({ settings, onSettingsChange, onClose }) => {
  const capabilities = [
    {
      key: 'web_search',
      name: 'Web Search',
      description: 'Search the web for current information',
    },
    {
      key: 'image_generation',
      name: 'Image Generation',
      description: 'Create images from text descriptions',
    },
    {
      key: 'data_analysis',
      name: 'Data Analysis',
      description: 'Analyze and process structured data',
    },
    {
      key: 'think',
      name: 'Think',
      description: 'Enhanced reasoning with step-by-step thinking',
    },
  ];

  const handleToggle = (key) => {
    onSettingsChange({
      ...settings,
      [key]: !settings[key],
    });
  };

  return (
    <div className="chat-controls-overlay" onClick={onClose}>
      <div className="chat-controls" onClick={(e) => e.stopPropagation()}>
        <div className="controls-header">
          <h2>Chat Controls</h2>
          <button className="close-button" onClick={onClose}>
            <FiX />
          </button>
        </div>
        
        <div className="controls-list">
          {capabilities.map((capability) => (
            <div key={capability.key} className="control-item">
              <div className="control-info">
                <h3>{capability.name}</h3>
                <p>{capability.description}</p>
              </div>
              <label className="toggle">
                <input
                  type="checkbox"
                  checked={settings[capability.key]}
                  onChange={() => handleToggle(capability.key)}
                />
                <span className="toggle-slider"></span>
              </label>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

export default ChatControls;