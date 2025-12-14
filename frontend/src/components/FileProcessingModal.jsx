import React from 'react';
import '../styles/FileProcessingModal.css';

const FileProcessingModal = ({ isVisible, fileName, documentType, structuredInfo, onClose, onProceed }) => {
  if (!isVisible) return null;

  const renderStructuredPreview = () => {
    if (!structuredInfo) return null;

    return (
      <div className="structured-preview">
        <h3>Data Preview</h3>
        
        <div className="data-stats">
          <div className="stat">
            <span className="label">Rows:</span>
            <span className="value">{structuredInfo.row_count}</span>
          </div>
          <div className="stat">
            <span className="label">Columns:</span>
            <span className="value">{structuredInfo.columns.length}</span>
          </div>
        </div>

        <div className="columns-info">
          <h4>Columns</h4>
          <div className="columns-list">
            {structuredInfo.columns.map((column, index) => (
              <div key={index} className="column-item">
                <span className="column-name">{column}</span>
                <span className="column-type">{structuredInfo.data_types[column] || 'unknown'}</span>
              </div>
            ))}
          </div>
        </div>

        {structuredInfo.sample_data && structuredInfo.sample_data.length > 0 && (
          <div className="sample-data">
            <h4>Sample Data (First 3 rows)</h4>
            <div className="table-container">
              <table>
                <thead>
                  <tr>
                    {structuredInfo.columns.map((column, index) => (
                      <th key={index}>{column}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {structuredInfo.sample_data.map((row, rowIndex) => (
                    <tr key={rowIndex}>
                      {structuredInfo.columns.map((column, colIndex) => (
                        <td key={colIndex}>
                          {row[column] !== null && row[column] !== undefined 
                            ? String(row[column]).substring(0, 50) + (String(row[column]).length > 50 ? '...' : '')
                            : 'N/A'}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {structuredInfo.summary_stats && Object.keys(structuredInfo.summary_stats).length > 0 && (
          <div className="summary-stats">
            <h4>Summary Statistics</h4>
            <div className="stats-grid">
              {Object.entries(structuredInfo.summary_stats).map(([column, stats]) => (
                <div key={column} className="stat-item">
                  <div className="stat-column">{column}</div>
                  <div className="stat-values">
                    {stats.mean !== null && <div>Mean: {stats.mean.toFixed(2)}</div>}
                    {stats.min !== null && <div>Min: {stats.min}</div>}
                    {stats.max !== null && <div>Max: {stats.max}</div>}
                    <div>Count: {stats.count}</div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    );
  };

  return (
    <div className="modal-overlay">
      <div className="modal-content">
        <h2>File Processing Complete</h2>
        
        <div className="file-info">
          <div className="file-name">{fileName}</div>
          <div className="document-type">
            {structuredInfo ? (
              <p>{fileName} uploaded successfully with {structuredInfo.row_count} rows and {structuredInfo.columns.length} columns. You can now ask questions about your data.</p>
            ) : (
              <p>{fileName} uploaded and processed successfully. You can now ask questions about the document content.</p>
            )}
          </div>
        </div>

        {structuredInfo && renderStructuredPreview()}

        <div className="modal-actions">
          <button className="btn-secondary" onClick={onClose}>
            View Only
          </button>
          <button className="btn-primary" onClick={onProceed}>
            Start Chatting
          </button>
        </div>
      </div>
    </div>
  );
};

export default FileProcessingModal;