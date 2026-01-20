import React from 'react';
import { Modal, List } from 'antd';

interface DebugDialogProps {
  visible: boolean;
  onCancel: () => void;
  testCaseIds: number[];
}

const DebugDialog: React.FC<DebugDialogProps> = ({ visible, onCancel, testCaseIds }) => {
  return (
    <Modal
      title="调试场景"
      open={visible}
      onCancel={onCancel}
      footer={null}
      width={720}
    >
      <p>功能完善中。以下为已选择的测试用例：</p>
      <List
        dataSource={testCaseIds}
        renderItem={(id) => <List.Item>测试用例 ID: {id}</List.Item>}
        locale={{ emptyText: '暂无选择' }}
      />
    </Modal>
  );
};

export default DebugDialog;



