import React, { useState, useEffect } from 'react';
import ChatInterface from './components/ChatInterface';
import ChatControls from './components/ChatControls';
import LoadingOverlay from './components/LoadingOverlay';
import FileProcessingModal from './components/FileProcessingModal';
import { chatAPI } from './services/api';
import './styles/App.css';

function App() {
  const [messages, setMessages] = useState([]);
  const [settings, setSettings] = useState({
    web_search: false,
    image_generation: false,
    data_analysis: false,
    think: false,
  });
  const [sessionId, setSessionId] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [showControls, setShowControls] = useState(false);
  const [uploadedFiles, setUploadedFiles] = useState([]);
  const [isProcessingFile, setIsProcessingFile] = useState(false);
  const [processingFileName, setProcessingFileName] = useState('');
  const [showFileModal, setShowFileModal] = useState(false);
  const [lastProcessedFile, setLastProcessedFile] = useState(null);

  useEffect(() => {
    // Generate a new session ID on app start
    const id = `session_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
    setSessionId(id);
    console.log('Generated session ID:', id);
  }, []);

  const handleSendMessage = async (content) => {
    if (!content.trim() || isLoading) return;

    const userMessage = { role: 'user', content };
    const newMessages = [...messages, userMessage];
    setMessages(newMessages);
    setIsLoading(true);

    try {
      const response = await chatAPI.sendMessage(newMessages, settings, sessionId);
      
      setMessages([...newMessages, response.assistant_message]);
      
      if (response.images && response.images.length > 0) {
        console.log('Images received:', response.images);
      }
    } catch (error) {
      console.error('Error sending message:', error);
      setMessages([
        ...newMessages,
        {
          role: 'assistant',
          content: 'Sorry, I encountered an error. Please try again.',
        },
      ]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleFileUpload = async (file) => {
    try {
      setIsProcessingFile(true);
      setProcessingFileName(file.name);
      
      const response = await chatAPI.uploadFile(file, sessionId);
      
      // Use the session ID from response if provided, otherwise keep current
      if (response.session_id) {
        setSessionId(response.session_id);
        console.log('Updated session ID:', response.session_id);
      }

      setUploadedFiles([...uploadedFiles, file.name]);
      setLastProcessedFile({
        fileName: file.name,
        documentType: response.document_type,
        structuredInfo: response.document_type === 'structured' ? {
          row_count: response.row_count,
          columns: response.columns || [],
          sample_data: response.sample_data || [],
          data_types: {}, // Backend doesn't send this currently
          summary_stats: {} // Backend doesn't send this currently
        } : null,
        metadata: {
          rows: response.row_count,
          columns: response.columns?.length
        }
      });
      
      setIsProcessingFile(false);
      setShowFileModal(true);
      
      return true;
    } catch (error) {
      console.error('Error uploading file:', error);
      setIsProcessingFile(false);
      return false;
    }
  };

  const handleFileModalClose = () => {
    setShowFileModal(false);
    setLastProcessedFile(null);
  };

  const handleFileModalProceed = () => {
    setShowFileModal(false);
    setLastProcessedFile(null);
    // No automatic message sent - user can now ask questions directly
  };

  const handleSettingsChange = (newSettings) => {
    setSettings(newSettings);
  };

  return (
    <div className="app">
      <div className="app-header">
        <h1>AI Chat Assistant</h1>
        {uploadedFiles.length > 0 && (
          <div className="uploaded-files">
            Files: {uploadedFiles.join(', ')}
          </div>
        )}
      </div>
      
      <ChatInterface
        messages={messages}
        onSendMessage={handleSendMessage}
        onFileUpload={handleFileUpload}
        isLoading={isLoading || isProcessingFile}
        onOpenSettings={() => setShowControls(true)}
      />
      
      <LoadingOverlay 
        isVisible={isProcessingFile}
        message={`Processing ${processingFileName}...`}
      />
      
      <FileProcessingModal 
        isVisible={showFileModal}
        fileName={lastProcessedFile?.fileName}
        documentType={lastProcessedFile?.documentType}
        structuredInfo={lastProcessedFile?.structuredInfo}
        onClose={handleFileModalClose}
        onProceed={handleFileModalProceed}
      />
      
      {showControls && (
        <ChatControls
          settings={settings}
          onSettingsChange={handleSettingsChange}
          onClose={() => setShowControls(false)}
        />
      )}
    </div>
  );
}

export default App;
