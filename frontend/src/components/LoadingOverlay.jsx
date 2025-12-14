import React from 'react';
import '../styles/LoadingOverlay.css';

const LoadingOverlay = ({ isVisible, message = "Processing your file...", progress }) => {
  if (!isVisible) return null;

  return (
    <div className="loading-overlay">
      <div className="loading-content">
        <div className="spinner"></div>
        <h3>{message}</h3>
        <p>Please wait while we analyze your document and prepare it for questions.</p>
        
        {progress && (
          <div className="progress-info">
            <div className="progress-bar">
              <div 
                className="progress-fill" 
                style={{ width: `${progress.percentage}%` }}
              ></div>
            </div>
            <div className="progress-text">
              {progress.stage} ({progress.percentage}%)
            </div>
          </div>
        )}
        
        <div className="processing-steps">
          <div className="step">📄 Reading document structure</div>
          <div className="step">🔍 Analyzing content</div>
          <div className="step">🧠 Creating embeddings</div>
          <div className="step">💾 Storing in vector database</div>
        </div>
      </div>
    </div>
  );
};

export default LoadingOverlay;