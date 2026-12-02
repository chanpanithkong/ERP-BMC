from app.db.base import Base  # noqa: F401
from app.modules.org.models import OrgBranch, OrgCompany, OrgCostCenter, OrgDepartment, OrgTenant  # noqa: F401
from app.modules.auth.models import AuthRefreshSession, AuthRole, AuthUser, AuthUserRole  # noqa: F401
from app.modules.mdm.models import (  # noqa: F401
    MdmBrand,
    MdmCategory,
    MdmExchangeRate,
    MdmPaymentMethod,
    MdmPriceList,
    MdmPriceListItem,
    MdmProduct,
    MdmTax,
    MdmUom,
    MdmUomConversion,
)
from app.modules.crm.models import (  # noqa: F401
    CrmActivity,
    CrmCustomer,
    CrmCustomerGroup,
    CrmLead,
    CrmLoyaltyProgram,
    CrmLoyaltyTransaction,
    CrmOpportunity,
    CrmPartyAddress,
)
from app.modules.sales.models import (  # noqa: F401
    SalesDelivery,
    SalesDeliveryLine,
    SalesInvoice,
    SalesInvoiceLine,
    SalesOrder,
    SalesOrderLine,
    SalesQuotation,
    SalesQuotationLine,
    SalesReturn,
    SalesReturnLine,
)
from app.modules.purchasing.models import (  # noqa: F401
    PurBillLine,
    PurGoodsReceipt,
    PurGrnLine,
    PurLandedCostAllocation,
    PurLandedCostVoucher,
    PurOrder,
    PurOrderLine,
    PurRequisition,
    PurReturn,
    PurReturnLine,
    PurRfq,
    PurRfqLine,
    PurRfqResponse,
    PurSupplier,
    PurSupplierBill,
    PurThreeWayMatchResult,
)
from app.modules.pos.models import PosOrder, PosOrderLine, PosShift, PosTerminal  # noqa: F401
from app.modules.inventory.models import (  # noqa: F401
    InvCostLayer,
    InvStockAdjustment,
    InvStockBalance,
    InvStockCount,
    InvStockCountLine,
    InvStockLedger,
    InvStockReservation,
    WmsBin,
    WmsPackage,
    WmsPickList,
    WmsPickListLine,
    WmsPutawayTask,
    WmsQualityInspection,
    WmsStockTransfer,
    WmsWarehouse,
)
from app.modules.accounting.models import (  # noqa: F401
    AccAccount,
    AccBankAccount,
    AccBankReconciliation,
    AccBankStatementLine,
    AccFiscalPeriod,
    AccFxRevaluationRun,
    AccJournalEntry,
    AccJournalLine,
    AccPayment,
    AccPaymentAllocation,
    AccPeriodCloseRun,
    AccTaxLedgerEntry,
    ArCollectionActivity,
    ArCustomerRefund,
    CashClosing,
)
from app.modules.hr.models import (  # noqa: F401
    HrAttendanceLog,
    HrEmployee,
    HrEmployeeDependent,
    HrEmploymentContract,
    HrHoliday,
    HrLeaveBalance,
    HrLeaveRequest,
    HrPerformanceReview,
    HrPosition,
)
from app.modules.payroll.models import (  # noqa: F401
    PayLoan,
    PayPayslip,
    PayPayslipLine,
    PayRun,
    PayStatutoryBracket,
    PayStatutoryConfig,
    PayStatutoryRateTable,
)
from app.modules.expenses.models import ExpBudget, ExpClaim  # noqa: F401
from app.modules.approvals.models import (  # noqa: F401
    AprAction,
    AprDelegation,
    AprInstance,
    AprRule,
    AprWorkflow,
    AprWorkflowStep,
)
from app.modules.fixed_assets.models import (  # noqa: F401
    FamAsset,
    FamAssetMaintenance,
    FamAssetTransaction,
    FamDepreciationSchedule,
)
from app.modules.manufacturing.models import MfgBom, MfgBomLine, MfgWorkOrder  # noqa: F401
from app.modules.projects.models import PrjProject, PrjTimesheet  # noqa: F401
from app.modules.docs_notify.models import (  # noqa: F401
    DmsDocument,
    DmsTemplate,
    NtfDelivery,
    NtfNotification,
    NtfTemplate,
    RptDefinition,
    RptRun,
)
from app.modules.admin.models import (  # noqa: F401
    SysAuditLog,
    SysBackgroundJob,
    SysBackupRun,
    SysIdempotencyKey,
    SysImportError,
    SysImportJob,
    SysIntegrationEndpoint,
    SysIntegrationLog,
    SysSequence,
    SysSetting,
)
