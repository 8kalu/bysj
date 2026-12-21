package org.dromara.erp.domain;

import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.io.Serial;
import java.io.Serializable;
import java.util.Date;

/**
 * 智能助理审计日志 ai_audit_log
 *
 * <p>只增不改，因此不继承 BaseEntity。</p>
 *
 * @author erp
 */
@Data
@TableName("ai_audit_log")
public class AiAuditLog implements Serializable {

    @Serial
    private static final long serialVersionUID = 1L;

    @TableId(value = "id")
    private Long id;

    /** 会话ID */
    private String sessionId;

    /** 提问用户 */
    private Long userId;

    /** 用户部门 */
    private Long deptId;

    /** 原始问题 */
    private String question;

    /** 改写后的查询 */
    private String rewrittenQuery;

    /** 意图（doc_qa/data_query/action/chitchat） */
    private String intent;

    /** 调用的工具名 */
    private String toolName;

    /** 工具入参（脱敏） */
    private String toolParams;

    /** 工具结果摘要 */
    private String toolResult;

    /** 最终回答 */
    private String answer;

    /** 命中文档（逗号分隔） */
    private String hitDocs;

    /** 耗时(ms) */
    private Integer latencyMs;

    /** 输入token */
    private Integer tokenIn;

    /** 输出token */
    private Integer tokenOut;

    /** 是否因权限被拒（0否 1是） */
    private String isDenied;

    /** 拒绝原因 */
    private String denyReason;

    /** 创建时间 */
    private Date createTime;
}
